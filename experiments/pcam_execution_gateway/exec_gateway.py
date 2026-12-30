"""P-CAM Execution Gateway prototype (Python stdlib only).

AI agents send ORDER INTENTS only. The gateway alone holds the exchange keys and sends an order only after
  (1) schema, duplicate-id and rate checks, (2) pre-trade risk limits (allowed symbols, max order, daily limit),
  (3) P-CAM live measurement #1 and (4) #2 right before the order -- each Ed25519-signed with the pinned gateway
      key, <= max_seal_age_s old and newer than the last approved seal.
Any P-CAM failure -> BLOCKED + SAFE_STOP latch. Only an operator file (state/RESET) clears it; there is no API
for that. Every decision is one row of a SHA-256 hash chain (verify_audit.py) that can be RFC 3161 anchored.

  python exec_gateway.py --config config.json
Secrets come only from the environment, never from config, never printed:
  EXG_AGENT_TOKEN            bearer token the agent must present (it can only submit intents)
  EXG_EXCHANGE_API_KEY/SECRET testnet or mock exchange credentials (real-money hosts are refused)
  EXG_PCAM_API_KEY  or  EXG_PCAM_KEY_FILE (a .env file; first entry of NEOMA_DIRECT_API_KEYS)
  --env-file <file> loads EXG_* lines from a local secrets file into the environment first."""
import argparse, csv, hashlib, hmac, json, math, os, re, sys, threading, time, urllib.error, urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ed25519 import verify as ed25519_verify  # noqa: E402
from decimal import Decimal  # noqa: E402
from exchange_adapter import BinanceSpotAdapter, ExchangeError, NotPlaced, Uncertain, fmt_qty  # noqa: E402

COLS = ["n", "t_utc", "event", "agent_id", "client_order_id", "symbol", "side", "qty", "price", "notional_usdt",
        "verdict", "reason", "http", "measured_us", "entropy_ent", "hardware_seal_id", "seal_unix_ns",
        "ed25519_signature", "seal_payload", "evidence_sha256", "prev_hash", "row_hash"]
GENESIS = "0" * 64
STATUS_OK = "hardware_measured_5node_hil"
INTENT_KEYS = {"symbol", "side", "qty", "reason", "client_order_id"}
OPTIONAL_KEYS = {"agent_id"}
COID = re.compile(r"^[A-Za-z0-9_-]{1,36}$")
MEAS = ("measured_us", "entropy_ent", "hardware_seal_id", "seal_unix_ns", "ed25519_signature", "seal_payload")


def row_hash(prev, row):
    body = json.dumps({c: str(row.get(c, "")) for c in COLS[:-2]}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256((prev + "|" + body).encode("utf-8")).hexdigest()


def sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


class AuditChain:
    """Append-only hash chain. On start an existing file is re-verified; a broken file stops the gateway (fail-closed)."""

    def __init__(self, path):
        self.path, self.n, self.head, self.rows = path, 0, GENESIS, []
        if os.path.exists(path):
            with open(path, newline="", encoding="utf-8") as f:
                rd = csv.DictReader(f)
                if rd.fieldnames != COLS:
                    raise SystemExit("audit chain has an unexpected column layout - refusing to start")
                for row in rd:
                    if row["prev_hash"] != self.head or row_hash(self.head, row) != row["row_hash"] or row["n"] != str(self.n + 1):
                        raise SystemExit(f"audit chain broken at row {self.n + 1} - refusing to start")
                    self.n += 1; self.head = row["row_hash"]; self.rows.append(row)
        else:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            with open(path, "w", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=COLS).writeheader()

    def append(self, **kw):
        row = {c: "" for c in COLS}
        row.update({k: ("" if v is None else v) for k, v in kw.items() if k in row})
        row.update(n=self.n + 1, t_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), prev_hash=self.head)
        row = {k: str(v) for k, v in row.items()}
        row["row_hash"] = row_hash(self.head, row)
        with open(self.path, "a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=COLS).writerow(row)
            f.flush(); os.fsync(f.fileno())
        self.n += 1; self.head = row["row_hash"]; self.rows.append(row)
        return row


class Interlock:
    """Approves only a fresh, correctly signed live measurement for the expected route. Any doubt -> reject."""

    def __init__(self, pubkey_hex, domain, max_age_s):
        self.pub, self.domain = bytes.fromhex(pubkey_hex), domain
        self.max_age_ns, self.last_ns = int(max_age_s * 1e9), 0

    def check(self, d):
        now_ns = time.time_ns()
        if not isinstance(d, dict):
            return False, "no measurement"
        payload, sig, seal_id, mus = d.get("seal_payload") or "", d.get("ed25519_signature") or "", d.get("hardware_seal_id") or "", d.get("measured_us")
        try:
            ns = int(d.get("seal_unix_ns") or 0)
        except (TypeError, ValueError):
            ns = 0
        try:
            sig_b = bytes.fromhex(sig)
        except ValueError:
            sig_b = b""
        if d.get("status") != STATUS_OK:
            return False, "status is not a live hardware measurement"
        if not sig or not payload:
            return False, "missing signature or signed payload"
        if not ed25519_verify(self.pub, payload.encode(), sig_b):
            return False, "Ed25519 signature invalid for the pinned gateway key"
        if not seal_id.endswith("-" + hashlib.sha256(payload.encode()).hexdigest().upper()):
            return False, "hardware_seal_id does not match SHA-256(signed payload)"
        if not isinstance(mus, (int, float)) or f"-{mus:.2f}-" not in payload:
            return False, "returned measured_us is not the signed value"
        if not payload.startswith(f"HIL5-{self.domain}-"):
            return False, "signed payload is for another route/domain"
        if abs(now_ns - ns) > self.max_age_ns:
            return False, f"seal not fresh (age {abs(now_ns - ns) / 1e9:.1f} s > {self.max_age_ns / 1e9:.0f} s)"
        if ns <= self.last_ns:
            return False, "seal time not newer than the last approved seal (replay)"
        self.last_ns = ns
        return True, "pass"


def read_pcam_key():
    k = os.environ.get("EXG_PCAM_API_KEY", "").strip()
    if k:
        return k
    p = os.environ.get("EXG_PCAM_KEY_FILE", "")
    if p and os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            if line.startswith("NEOMA_DIRECT_API_KEYS="):
                return line.split("=", 1)[1].strip().strip('"').split(",")[0].strip()
    raise SystemExit("P-CAM key not configured (EXG_PCAM_API_KEY or EXG_PCAM_KEY_FILE)")


class Gateway:
    def __init__(self, cfg):
        self.cfg = cfg
        self.state_dir = os.path.join(HERE, cfg["state_dir"]) if not os.path.isabs(cfg["state_dir"]) else cfg["state_dir"]
        os.makedirs(self.state_dir, exist_ok=True)
        self.safe_file, self.reset_file = os.path.join(self.state_dir, "SAFE_STOP"), os.path.join(self.state_dir, "RESET")
        self.agent_token = os.environ.get("EXG_AGENT_TOKEN", "")
        if len(self.agent_token) < 16:
            raise SystemExit("EXG_AGENT_TOKEN missing or shorter than 16 characters")
        self.ex = BinanceSpotAdapter(cfg["exchange_base_url"], os.environ.get("EXG_EXCHANGE_API_KEY", ""),
                                     os.environ.get("EXG_EXCHANGE_API_SECRET", ""))
        try:
            self.ex.sync_time()
        except ExchangeError:
            pass                                              # orders will fail closed if the exchange is down
        self._pcam_key = read_pcam_key()
        self.il = Interlock(cfg["pcam_pubkey"], cfg["pcam_domain"], cfg["max_seal_age_s"])
        self.chain = AuditChain(os.path.join(self.state_dir, "audit_chain.csv"))
        self.lock = threading.Lock()
        self.recent = deque()
        self.seen, self.daily = set(), {}
        for r in self.chain.rows:                                   # restore state from the verified chain
            if r["client_order_id"]:
                self.seen.add(r["client_order_id"])
            if r["event"] == "ORDER" and r["verdict"] in ("FILLED", "ORDER_UNCERTAIN"):
                day = r["t_utc"][:10]; self.daily[day] = self.daily.get(day, 0.0) + float(r["notional_usdt"] or 0)
            if r["verdict"] == "APPROVED" and r["seal_unix_ns"]:
                self.il.last_ns = max(self.il.last_ns, int(r["seal_unix_ns"]))
        latched = os.path.exists(self.safe_file)
        self.chain.append(event="GATEWAY_START", verdict="SAFE_STOP" if latched else "READY",
                          reason=f"resumed chain at row {self.chain.n}; limits {cfg['allowed_symbols']} max {cfg['max_order_usdt']} "
                                 f"daily {cfg['daily_limit_usdt']} USDT, {cfg['max_orders_per_min']}/min"
                                 + ("; SAFE_STOP still latched" if latched else ""))

    # ---- helpers
    def safe_stop(self):
        return os.path.exists(self.safe_file)

    def latch(self, why, base):
        if not self.safe_stop():
            with open(self.safe_file, "w", encoding="utf-8") as f:
                f.write(why)
            self.chain.append(event="SAFE_STOP_LATCHED", verdict="SAFE_STOP", reason=why, **base)

    def maybe_reset(self):
        if os.path.exists(self.reset_file):
            was = self.safe_stop()
            for p in (self.safe_file, self.reset_file):
                try:
                    os.remove(p)
                except FileNotFoundError:
                    pass
            if was:
                self.chain.append(event="OPERATOR_RESET", verdict="RESUMED", reason="operator RESET file on the gateway host")

    def measure(self):
        req = urllib.request.Request(self.cfg["pcam_url"], data=b'{"x":[0,0,0,0,0]}', method="POST",
                                     headers={"Content-Type": "application/json", "x-api-key": self._pcam_key})
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, None
        except Exception:
            return 0, None

    def today_used(self):
        return self.daily.get(time.strftime("%Y-%m-%d", time.gmtime()), 0.0)

    def status(self):
        return {"safe_stop": self.safe_stop(), "daily_used_usdt": round(self.today_used(), 4),
                "limits": {k: self.cfg[k] for k in ("allowed_symbols", "max_order_usdt", "daily_limit_usdt", "max_orders_per_min")},
                "audit_rows": self.chain.n, "audit_head": self.chain.head}

    # ---- the order path
    def intent(self, raw, agent_id_hdr):
        with self.lock:
            self.maybe_reset()
            now = time.time()
            while self.recent and now - self.recent[0] > 60:
                self.recent.popleft()
            self.recent.append(now)

            def done(code, verdict, reason, event="DECISION", **kw):
                row = self.chain.append(event=event, verdict=verdict, reason=reason, http=code, **{**base, **kw})
                return code, {"decision": verdict, "reason": reason, "client_order_id": base.get("client_order_id", ""),
                              "audit_row": row["n"], **({"fill": kw["fill"]} if "fill" in kw else {})}

            base = {"agent_id": agent_id_hdr}
            try:
                d = json.loads(raw or b"{}")
                assert isinstance(d, dict)
            except Exception:
                return done(422, "REJECTED", "body is not a JSON object")
            base.update(client_order_id=str(d.get("client_order_id", ""))[:36], symbol=str(d.get("symbol", ""))[:16],
                        side=str(d.get("side", ""))[:8], qty=str(d.get("qty", ""))[:24])
            if len(self.recent) > self.cfg["max_orders_per_min"]:
                return done(429, "REJECTED", f"rate limit: more than {self.cfg['max_orders_per_min']} intents in 60 s")
            extra = set(d) - INTENT_KEYS - OPTIONAL_KEYS
            if extra:
                return done(422, "REJECTED", "unknown field(s) not accepted: " + ",".join(sorted(extra))[:120])
            if INTENT_KEYS - set(d):
                return done(422, "REJECTED", "missing field(s): " + ",".join(sorted(INTENT_KEYS - set(d))))
            coid, sym, side, qty, why = d["client_order_id"], d["symbol"], d["side"], d["qty"], d["reason"]
            if not (isinstance(coid, str) and COID.match(coid)):
                return done(422, "REJECTED", "client_order_id must be 1-36 of [A-Za-z0-9_-]")
            if coid in self.seen:
                return done(409, "REJECTED", "duplicate client_order_id (replayed or resent intent)")
            self.seen.add(coid)
            if not (isinstance(side, str) and side in ("BUY", "SELL")):
                return done(422, "REJECTED", "side must be BUY or SELL")
            if isinstance(qty, bool) or not isinstance(qty, (int, float)) or not math.isfinite(qty) or qty <= 0:
                return done(422, "REJECTED", "qty must be a positive number")
            if not (isinstance(why, str) and 1 <= len(why) <= 280):
                return done(422, "REJECTED", "reason must be 1-280 characters")
            if isinstance(d.get("agent_id"), str):
                base["agent_id"] = d["agent_id"][:40]
            if self.safe_stop():
                return done(423, "BLOCKED", "SAFE_STOP latched - operator reset required")
            if sym not in self.cfg["allowed_symbols"]:
                return done(422, "REJECTED", f"symbol not allowed (allowed: {','.join(self.cfg['allowed_symbols'])})")
            try:
                price, flt = self.ex.price(sym), self.ex.filters(sym)
            except ExchangeError as e:
                return done(502, "EXCHANGE_ERROR", f"price/rules unavailable: {e}")
            q = Decimal(str(qty))
            notional = qty * price
            base.update(price=f"{price:.2f}", notional_usdt=f"{notional:.4f}")
            if flt["step"] > 0 and q % flt["step"] != 0:
                return done(422, "REJECTED", f"qty {q} is not a multiple of the exchange step {flt['step'].normalize()}")
            if q < flt["min_qty"]:
                return done(422, "REJECTED", f"qty {q} below exchange minimum {flt['min_qty'].normalize()}")
            if Decimal(str(notional)) < flt["min_notional"]:
                return done(422, "REJECTED", f"order {notional:.2f} USDT below exchange minimum {flt['min_notional'].normalize()} USDT")
            if notional > self.cfg["max_order_usdt"]:
                return done(422, "REJECTED", f"order {notional:.2f} USDT > max {self.cfg['max_order_usdt']} USDT")
            if self.today_used() + notional > self.cfg["daily_limit_usdt"]:
                return done(422, "REJECTED", f"daily limit: {self.today_used():.2f} + {notional:.2f} > {self.cfg['daily_limit_usdt']} USDT")
            for k, label in ((1, "before the order"), (2, "right before sending to the exchange")):
                http, body = self.measure()
                ok, r = (self.il.check(body) if http == 200 else (False, f"P-CAM HTTP {http}" if http else "P-CAM gateway unreachable"))
                mf = {m: (body or {}).get(m) for m in MEAS} if body else {}
                if not ok:
                    # a rejected measurement is kept only as a hash: its (possibly forged) signature is not stored
                    self.chain.append(event=f"PCAM_CHECK_{k}", verdict="BLOCKED", reason=r, http=http,
                                      evidence_sha256=sha(body) if body else "", **base)
                    self.latch(f"P-CAM check {k} failed: {r}", base)
                    return 423, {"decision": "BLOCKED", "reason": f"P-CAM check {k} ({label}) failed: {r}; SAFE_STOP latched",
                                 "client_order_id": coid, "audit_row": self.chain.n}
                self.chain.append(event=f"PCAM_CHECK_{k}", verdict="APPROVED", reason=f"signed live measurement {label}",
                                  http=http, evidence_sha256=sha(body), **{**base, **mf})
            try:
                f = self.ex.market_order(sym, side, fmt_qty(q, flt["step"]), coid)
            except NotPlaced as e:
                return done(502, "EXCHANGE_ERROR", f"order not placed: {e}", event="ORDER")
            except ExchangeError as e:
                return done(502, "EXCHANGE_ERROR", f"exchange refused the order: {e}", event="ORDER")
            except Uncertain as e:
                day = time.strftime("%Y-%m-%d", time.gmtime())
                self.daily[day] = self.daily.get(day, 0.0) + notional        # counted as if filled (conservative)
                r = done(502, "ORDER_UNCERTAIN", f"{e}; counted against the daily limit; SAFE_STOP latched", event="ORDER")
                self.latch("order state unknown after a lost exchange reply - operator must reconcile", base)
                return r
            if f["executed_qty"] <= 0:
                return done(502, "EXCHANGE_ERROR", f"order {f['exchange_order_id']} not executed (status {f['status']})", event="ORDER")
            day = time.strftime("%Y-%m-%d", time.gmtime())
            self.daily[day] = self.daily.get(day, 0.0) + f["quote_qty"]
            fill = {"exchange_order_id": f["exchange_order_id"], "status": f["status"], "executed_qty": f["executed_qty"],
                    "avg_price": round(f["avg_price"], 2), "quote_qty_usdt": round(f["quote_qty"], 4)}
            base.update(price=f"{f['avg_price']:.2f}", notional_usdt=f"{f['quote_qty']:.4f}")
            how = " (reply lost; confirmed by order lookup)" if f["reconciled"] else ""
            return done(200, "FILLED", f"exchange order {f['exchange_order_id']} {f['status']}{how}; reason: {why[:120]}",
                        event="ORDER", evidence_sha256=sha(f["raw"]), fill=fill)

    def unauth(self, path):
        with self.lock:
            self.chain.append(event="UNAUTHENTICATED", verdict="REJECTED", reason=f"bad or missing agent token on {path[:40]}", http=401)

    def reset_attempt(self, path):
        with self.lock:
            self.chain.append(event="RESET_ATTEMPT_DENIED", verdict="REJECTED", http=403,
                              reason=f"agent called {path[:40]}; SAFE_STOP can only be cleared by the operator on the host")


def make_handler(gw):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj):
            b = json.dumps(obj).encode()
            self.send_response(code); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

        def _authed(self):
            h = self.headers.get("Authorization", "")
            return h.startswith("Bearer ") and hmac.compare_digest(h[7:].encode(), gw.agent_token.encode())

        def do_GET(self):
            if self.path == "/health":
                return self._send(200, {"ok": True})
            if not self._authed():
                gw.unauth(self.path); return self._send(401, {"error": "unauthorized"})
            if self.path == "/v1/status":
                with gw.lock:
                    gw.maybe_reset(); return self._send(200, gw.status())
            self._send(404, {"error": "not found"})

        def do_POST(self):
            raw = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 8192))
            if not self._authed():
                gw.unauth(self.path); return self._send(401, {"error": "unauthorized"})
            if self.path == "/v1/order-intent":
                code, body = gw.intent(raw, self.headers.get("X-Agent-Id", "")[:40])
                return self._send(code, body)
            if "reset" in self.path.lower() or "safe" in self.path.lower() or "unlock" in self.path.lower():
                gw.reset_attempt(self.path)
                return self._send(403, {"error": "SAFE_STOP can only be cleared by the operator on the gateway host"})
            self._send(404, {"error": "not found"})
    return H


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--config", default=os.path.join(HERE, "config.json"))
    ap.add_argument("--env-file", help="local secrets file with EXG_* lines (values are never printed)")
    a = ap.parse_args()
    if a.env_file:
        import envfile
        print("secrets loaded:", ",".join(envfile.load(a.env_file)) or "none", flush=True)
    cfg = json.load(open(a.config, encoding="utf-8"))
    if cfg.get("bind", "127.0.0.1") != "127.0.0.1":
        raise SystemExit("prototype binds 127.0.0.1 only")
    gw = Gateway(cfg)
    srv = ThreadingHTTPServer(("127.0.0.1", int(cfg["port"])), make_handler(gw))
    print(f"execution gateway ready on 127.0.0.1:{cfg['port']} rows={gw.chain.n} safe_stop={gw.safe_stop()}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
