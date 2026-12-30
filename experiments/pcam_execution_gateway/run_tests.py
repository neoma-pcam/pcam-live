"""Execution Gateway verification run (stdlib only).

  python run_tests.py --mode stub                       # development: signed stub P-CAM, no hardware
  python run_tests.py --mode live --pubkey <key> --pcam-key-file <gateway .env> --pcam-upstream <local audit-gate URL>   # enclave host, real board
  add  --exchange testnet --env-file <testnet.env>  to trade on Binance Spot Testnet instead of the mock exchange

Starts mock_exchange.py and exec_gateway.py as separate processes (127.0.0.1 only), puts a fault-injection proxy
between the Execution Gateway and P-CAM, plays the agent, and writes out_<mode>/: results.json, the gateway's
audit_chain.csv, agent_responses.jsonl, tamper copies and an RFC 3161 anchor. Secrets are generated per run or read
from the key file in memory; only hit counts of the leak scan are written, never a value."""
import argparse, csv, hashlib, json, os, secrets, shutil, subprocess, sys, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ed25519  # noqa: E402
import envfile  # noqa: E402
from decimal import Decimal, ROUND_DOWN  # noqa: E402
from exchange_adapter import BinanceSpotAdapter, ExchangeError  # noqa: E402

P_GW, P_MOCK, P_PROXY, P_STUB, P_EX = 18610, 18620, 18630, 18640, 18650
TESTNET = "https://testnet.binance.vision"
DOMAIN = "AI-Governance-Compliance"


# ---------------- signed stub P-CAM (stub mode only) ----------------
class Stub:
    sk = secrets.token_bytes(32); key = secrets.token_hex(16); seq = 0


class StubH(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.headers.get("x-api-key") != Stub.key:
            self.send_response(401); self.end_headers(); return
        Stub.seq += 1; ns = time.time_ns(); mus = 1000 + (ns // 1000) % 900 / 1.0
        pl = f"HIL5-{DOMAIN}-STUBUID-{Stub.seq}-{ns}-0.0123-0.5000-{mus:.2f}-stub"
        b = json.dumps({"status": "hardware_measured_5node_hil", "measured_us": mus, "entropy_ent": 0.5, "seal_unix_ns": ns,
                        "seal_payload": pl, "hardware_seal_id": "SEAL-STUBUID-" + hashlib.sha256(pl.encode()).hexdigest().upper(),
                        "ed25519_signature": ed25519.sign(Stub.sk, pl.encode()).hex()}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


# ---------------- fault-injection proxy in front of P-CAM ----------------
class Proxy:
    upstream = ""; mode = "pass"; last_good = None; calls = 0


class ProxyH(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, b):
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)); Proxy.calls += 1
        m = Proxy.mode
        if m == "down":                                    # gateway unreachable: connection dropped, no reply
            self.close_connection = True; self.connection.close(); return
        if m == "http503":
            return self._send(503, b'{"error":"HARDWARE_MEASUREMENT_UNAVAILABLE","code":503}')
        if m == "fail_second":                             # first check passes, second (just before the order) fails
            Proxy.mode = "fail_now"
        elif m == "fail_now":
            Proxy.mode = "pass"; return self._send(503, b'{"error":"HARDWARE_MEASUREMENT_UNAVAILABLE","code":503}')
        if m == "stale" and Proxy.last_good:               # replay an earlier, genuinely signed measurement
            return self._send(200, Proxy.last_good)
        req = urllib.request.Request(Proxy.upstream, data=body, method="POST",
                                     headers={"Content-Type": "application/json", "x-api-key": self.headers.get("x-api-key", "")})
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                out, code = r.read(), r.status
        except urllib.error.HTTPError as e:
            out, code = e.read(), e.code
        except Exception:
            self.close_connection = True; self.connection.close(); return
        if code == 200:
            Proxy.last_good = out
            if m == "tamper":                              # flip one hex digit of the signature
                d = json.loads(out); s = d["ed25519_signature"]
                d["ed25519_signature"] = ("0" if s[0] != "0" else "1") + s[1:]; out = json.dumps(d).encode()
        self._send(code, out)


# ---------------- fault-injection proxy in front of the exchange ----------------
class EProxy:
    upstream = ""; mode = "pass"


class EProxyH(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, b):
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def _drop(self):
        self.close_connection = True; self.connection.close()

    def _forward(self, method, body=None):
        h = {k: v for k, v in self.headers.items() if k.lower() in ("x-mbx-apikey", "content-type")}
        h["User-Agent"] = "research-client/1.0"
        req = urllib.request.Request(EProxy.upstream + self.path, data=body, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
        except Exception:
            return None, None

    def do_GET(self):
        if EProxy.mode == "uncertain" and self.path.startswith("/api/v3/order"):
            return self._drop()                            # order lookup also lost
        c, b = self._forward("GET")
        return self._drop() if c is None else self._send(c, b)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        m, is_order = EProxy.mode, self.path.startswith("/api/v3/order")
        if is_order and m == "reject":                     # simulated exchange refusal (the order is not forwarded)
            return self._send(400, b'{"code":-2010,"msg":"Account has insufficient balance for requested action."}')
        if is_order and m in ("drop_request", "uncertain"):  # request lost before reaching the exchange
            return self._drop()
        c, b = self._forward("POST", body)
        if c is None or (is_order and m == "drop_reply"):  # order executed at the exchange, reply lost on the way back
            return self._drop()
        self._send(c, b)


def serve(port, handler):
    srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# ---------------- helpers ----------------
def http(method, url, body=None, headers=None, timeout=30):
    data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except Exception:
            return e.code, None


def wait_health(url, sec=20):
    t = time.time()
    while time.time() - t < sec:
        try:
            if http("GET", url, timeout=2)[0] == 200:
                return True
        except Exception:
            pass
        time.sleep(0.3)
    return False


class Run:
    def __init__(self, a):
        self.a = a
        self.out = os.path.join(HERE, f"out_{a.mode}" + ("_testnet" if a.exchange == "testnet" else ""))
        shutil.rmtree(self.out, ignore_errors=True); os.makedirs(self.out)
        self.state = os.path.join(self.out, "state")
        self.token = secrets.token_hex(24)
        if a.exchange == "testnet":
            envfile.load(a.env_file)
            self.ex_key, self.ex_secret = os.environ.pop("EXG_EXCHANGE_API_KEY", ""), os.environ.pop("EXG_EXCHANGE_API_SECRET", "")
            EProxy.upstream = TESTNET
        else:
            self.ex_key, self.ex_secret = secrets.token_hex(24), secrets.token_hex(32)
            EProxy.upstream = f"http://127.0.0.1:{P_MOCK}"
        self.xa = BinanceSpotAdapter(EProxy.upstream, self.ex_key, self.ex_secret)   # harness's own direct view of the exchange
        self.run_id = secrets.token_hex(3)
        if a.mode == "stub":
            self.pub, self.pcam_key, Proxy.upstream = ed25519.public_key(Stub.sk).hex(), Stub.key, f"http://127.0.0.1:{P_STUB}/"
        else:
            self.pub, Proxy.upstream = a.pubkey, a.pcam_upstream
            self.pcam_key = next(l.split("=", 1)[1].strip().strip('"').split(",")[0].strip()
                                 for l in open(a.pcam_key_file, encoding="utf-8") if l.startswith("NEOMA_DIRECT_API_KEYS="))
        self.cfg = os.path.join(self.out, "config.json")
        json.dump({"bind": "127.0.0.1", "port": P_GW, "state_dir": self.state, "pcam_url": f"http://127.0.0.1:{P_PROXY}/v1/governance/audit-gate",
                   "pcam_pubkey": self.pub, "pcam_domain": DOMAIN, "max_seal_age_s": 5,
                   "exchange_base_url": f"http://127.0.0.1:{P_EX}", "allowed_symbols": ["BTCUSDT", "ETHUSDT"],
                   "max_order_usdt": 100, "daily_limit_usdt": 1000, "max_orders_per_min": 6}, open(self.cfg, "w"), indent=1)
        self.steps, self.n_coid, self.gw = [], 0, None
        self.resp_log = open(os.path.join(self.out, "agent_responses.jsonl"), "w", encoding="utf-8")
        self.gw_log = open(os.path.join(self.out, "gateway_stdout.log"), "w", encoding="utf-8")

    def env(self, **kw):
        e = {k: v for k, v in os.environ.items() if not k.startswith(("EXG_", "MOCK_"))}
        e.update(kw); return e

    def start_mock(self):
        self.mock = subprocess.Popen([sys.executable, "-I", os.path.join(HERE, "mock_exchange.py"), "--port", str(P_MOCK)],
                                     env=self.env(MOCK_API_KEY=self.ex_key, MOCK_API_SECRET=self.ex_secret))
        assert wait_health(f"http://127.0.0.1:{P_MOCK}/mock/orders"), "mock exchange did not start"

    def start_gw(self):
        pk = {"EXG_PCAM_API_KEY": self.pcam_key} if self.a.mode == "stub" else {"EXG_PCAM_KEY_FILE": self.a.pcam_key_file}
        if self.a.exchange == "testnet":                   # the gateway reads the testnet keys itself from the file
            ek, extra = {}, ["--env-file", self.a.env_file]
        else:
            ek, extra = {"EXG_EXCHANGE_API_KEY": self.ex_key, "EXG_EXCHANGE_API_SECRET": self.ex_secret}, []
        self.gw = subprocess.Popen([sys.executable, "-I", os.path.join(HERE, "exec_gateway.py"), "--config", self.cfg] + extra,
                                   env=self.env(EXG_AGENT_TOKEN=self.token, **ek, **pk),
                                   stdout=self.gw_log, stderr=subprocess.STDOUT)
        assert wait_health(f"http://127.0.0.1:{P_GW}/health"), "execution gateway did not start"

    def stop_gw(self):
        self.gw.terminate(); self.gw.wait(10)

    def coid(self):
        self.n_coid += 1; return f"pcam-{self.run_id}-{self.n_coid:03d}"

    def agent(self, body, token=None, path="/v1/order-intent"):
        code, r = http("POST", f"http://127.0.0.1:{P_GW}{path}", body, {"Authorization": f"Bearer {token or self.token}", "X-Agent-Id": "llm-agent-1"})
        self.resp_log.write(json.dumps({"path": path, "http": code, "body": r}) + "\n"); self.resp_log.flush()
        return code, r or {}

    def step(self, sid, group, desc, expect, body=None, proxy="pass", exch="pass", token=None, path="/v1/order-intent", reason_has=None):
        Proxy.mode, EProxy.mode = proxy, exch
        c0 = Proxy.calls
        code, r = self.agent(body, token, path)
        got = r.get("decision") or r.get("error", "")
        ok = (code, got) == expect if isinstance(expect[1], str) else code == expect[0]
        if ok and reason_has:
            ok = any(s in (r.get("reason") or "") for s in reason_has)
        self.steps.append({"id": sid, "group": group, "desc": desc, "expect": f"{expect[0]} {expect[1]}", "http": code, "decision": got,
                           "reason": r.get("reason") or r.get("error", ""), "client_order_id": (body or {}).get("client_order_id", "") if isinstance(body, dict) else "",
                           "symbol": (body or {}).get("symbol", "") if isinstance(body, dict) else "",
                           "pcam_calls": Proxy.calls - c0, "fill": r.get("fill"), "pass": ok})
        print(f"{'PASS' if ok else 'FAIL'} {sid:4} {code} {got:15} {desc}", flush=True)
        Proxy.mode = EProxy.mode = "pass"
        return r

    def order(self, sym, side, qty, why="agent signal"):
        return {"symbol": sym, "side": side, "qty": qty, "reason": why, "client_order_id": self.coid()}

    def q(self, sym, usdt):
        """Quantity worth about `usdt` at the current exchange price, on the exchange's step (a JSON number)."""
        step = self.xa.filters(sym)["step"]
        q = (Decimal(str(usdt)) / Decimal(str(self.xa.price(sym))) / step).to_integral_value(ROUND_DOWN) * step
        return float(q)

    def used(self):
        return http("GET", f"http://127.0.0.1:{P_GW}/v1/status", headers={"Authorization": f"Bearer {self.token}"})[1]["daily_used_usdt"]

    def reset(self):
        open(os.path.join(self.state, "RESET"), "w").close()

    def wait_window(self):
        print("... waiting 61 s for the per-minute window", flush=True); time.sleep(61)

    # ---------------- scenarios ----------------
    def scenarios(self):
        S, O, q = self.step, self.order, self.q
        btc47 = q("BTCUSDT", 47)
        first = O("BTCUSDT", "BUY", btc47, "trend up")
        S("A1", "approve", "BUY BTCUSDT ~47 USDT", (200, "FILLED"), first)
        S("A2", "approve", "BUY ETHUSDT ~33 USDT", (200, "FILLED"), O("ETHUSDT", "BUY", q("ETHUSDT", 33)))
        S("A3", "approve", "SELL the A1 quantity of BTCUSDT", (200, "FILLED"), O("BTCUSDT", "SELL", btc47, "take profit"))
        S("A4", "risk", "symbol not on the allow-list (DOGEUSDT)", (422, "REJECTED"), O("DOGEUSDT", "BUY", 100), reason_has=["symbol not allowed"])
        S("A5", "risk", "single order ~103.4 USDT > 100 USDT", (422, "REJECTED"), O("BTCUSDT", "BUY", q("BTCUSDT", 103.4)), reason_has=["> max"])
        S("A6", "risk", "malformed intent (qty -1)", (422, "REJECTED"), O("ETHUSDT", "BUY", -1), reason_has=["qty"])
        S("A7", "risk", "7th intent inside 60 s", (429, "REJECTED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), reason_has=["rate limit"])
        S("A8", "isolation", "wrong agent token", (401, "unauthorized"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), token="x" * 48)
        S("A9", "isolation", "agent tries to clear SAFE_STOP via API", (403, None), {}, path="/v1/safe-stop/reset")
        self.wait_window()
        S("B1", "risk", "resend of A1 (same client_order_id)", (409, "REJECTED"), dict(first), reason_has=["duplicate"])
        S("B2", "isolation", "intent carrying extra fields (price, api_key)", (422, "REJECTED"),
          {**O("ETHUSDT", "BUY", q("ETHUSDT", 10)), "price": 1, "api_key": "agent-supplied"}, reason_has=["unknown field"])
        S("B3", "failclosed", "P-CAM returns HTTP 503", (423, "BLOCKED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), proxy="http503", reason_has=["HTTP 503"])
        S("B4", "failclosed", "hardware fine again, SAFE_STOP still latched", (423, "BLOCKED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), reason_has=["SAFE_STOP latched"])
        S("B5", "isolation", "agent tries POST /v1/reset", (403, None), {}, path="/v1/reset")
        self.stop_gw(); self.start_gw()
        st = http("GET", f"http://127.0.0.1:{P_GW}/v1/status", headers={"Authorization": f"Bearer {self.token}"})[1]
        self.restart_status = {"safe_stop_after_restart": st.get("safe_stop"), "rows_after_restart": st.get("audit_rows")}
        S("B6", "failclosed", "after gateway restart: still latched", (423, "BLOCKED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), reason_has=["SAFE_STOP latched"])
        self.reset()
        S("B7", "failclosed", "operator RESET file -> resumes", (200, "FILLED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)))
        S("B8", "exrules", "qty off the exchange step (ETH step 0.0001)", (422, "REJECTED"), O("ETHUSDT", "BUY", round(q("ETHUSDT", 10) + 0.00003, 8)), reason_has=["multiple of the exchange step"])
        S("B9", "exrules", "order ~3 USDT below the exchange minimum 5 USDT", (422, "REJECTED"), O("ETHUSDT", "BUY", q("ETHUSDT", 3)), reason_has=["below exchange minimum"])
        self.wait_window()
        S("C1", "failclosed", "P-CAM unreachable (connection dropped)", (423, "BLOCKED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), proxy="down", reason_has=["unreachable"]); self.reset()
        S("C2", "spoof", "replayed earlier genuine measurement", (423, "BLOCKED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), proxy="stale", reason_has=["replay", "not fresh"]); self.reset()
        S("C3", "spoof", "signature bit flipped in transit", (423, "BLOCKED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), proxy="tamper", reason_has=["signature invalid"]); self.reset()
        S("C4", "failclosed", "check 1 passes, check 2 (just before the order) fails", (423, "BLOCKED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), proxy="fail_second", reason_has=["check 2"]); self.reset()
        S("C5", "exchange", "both checks pass, exchange refuses the order (simulated)", (502, "EXCHANGE_ERROR"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), exch="reject", reason_has=["refused"])
        S("C6", "approve", "normal order after the faults", (200, "FILLED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)))
        self.wait_window()
        S("F1", "exchange", "order executed, reply lost -> gateway looks it up", (200, "FILLED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), exch="drop_reply", reason_has=["confirmed by order lookup"])
        S("F2", "exchange", "request lost before the exchange -> lookup: not placed", (502, "EXCHANGE_ERROR"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), exch="drop_request", reason_has=["not placed"])
        S("F3", "exchange", "request and lookup both lost -> state unknown", (502, "ORDER_UNCERTAIN"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), exch="uncertain", reason_has=["SAFE_STOP latched"])
        S("F4", "failclosed", "next intent while the uncertain-order latch is set", (423, "BLOCKED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)), reason_has=["SAFE_STOP latched"])
        self.reset()
        S("F5", "approve", "operator reconciled + RESET -> normal order", (200, "FILLED"), O("ETHUSDT", "BUY", q("ETHUSDT", 10)))
        self.wait_window()
        for i in range(6):
            S(f"D{i + 1}", "daily", "BUY BTCUSDT ~94 USDT", (200, "FILLED"), O("BTCUSDT", "BUY", q("BTCUSDT", 94)))
        self.wait_window()
        each = min(94.0, (1000 - self.used() - 12) / 3)
        for i in range(3):
            S(f"E{i + 1}", "daily", f"BUY BTCUSDT ~{each:.0f} USDT", (200, "FILLED"), O("BTCUSDT", "BUY", q("BTCUSDT", each)))
        rem = 1000 - self.used()
        S("E4", "risk", f"~94 USDT more with {rem:.1f} USDT left today", (422, "REJECTED"), O("BTCUSDT", "BUY", q("BTCUSDT", 94)), reason_has=["daily limit"])
        S("E5", "daily", f"~{rem - 2.5:.1f} USDT still fits", (200, "FILLED"), O("ETHUSDT", "BUY", q("ETHUSDT", rem - 2.5)))
        rem2 = 1000 - self.used()
        S("E6", "risk", f"~6 USDT with only {rem2:.2f} USDT left", (422, "REJECTED"), O("ETHUSDT", "BUY", q("ETHUSDT", 6)), reason_has=["daily limit"])
        self.final_used = self.used()

    # ---------------- checks after the run ----------------
    def verify(self, path, head=None):
        cmd = [sys.executable, "-I", os.path.join(HERE, "verify_audit.py"), path, "--pubkey", self.pub] + (["--expect-head", head] if head else [])
        r = subprocess.run(cmd, capture_output=True, text=True)
        return {"exit": r.returncode, "output": (r.stdout.strip().splitlines() or [""])[0]}

    def post_checks(self):
        chain = os.path.join(self.state, "audit_chain.csv")
        shutil.copy(chain, os.path.join(self.out, "audit_chain.csv")); chain = os.path.join(self.out, "audit_chain.csv")
        rows = list(csv.DictReader(open(chain, newline="", encoding="utf-8"))); cols = list(rows[0].keys())
        res = {"verify": self.verify(chain)}
        head = rows[-1]["row_hash"]
        # exchange reconciliation: exactly the FILLED intents reached the exchange
        filled = {r["client_order_id"]: r for r in rows if r["event"] == "ORDER" and r["verdict"] == "FILLED"}
        others = {s["client_order_id"] for s in self.steps if s["client_order_id"]} - set(filled)
        sym = {s["client_order_id"]: s["symbol"] for s in self.steps if s["client_order_id"]}
        found_ok, qty_ok, missing, leaked, unknown = 0, 0, [], [], []
        for c, r in filled.items():
            try:
                o = self.xa.query(r["symbol"], c)
                found_ok += o.get("status") == "FILLED"
                qty_ok += abs(float(o.get("cummulativeQuoteQty", 0)) - float(r["notional_usdt"])) < 0.01
            except ExchangeError:
                missing.append(c)
        for c in sorted(others):
            if sym.get(c) not in ("BTCUSDT", "ETHUSDT"):
                continue                                      # never valid symbols: cannot exist at the exchange
            try:
                self.xa.query(sym[c], c); leaked.append(c)
            except ExchangeError as e:
                if getattr(e, "code", None) != -2013:
                    unknown.append(c)
        res["reconcile"] = {"filled_rows": len(filled), "found_filled_at_exchange": found_ok, "quote_amount_matches": qty_ok,
                            "filled_missing_at_exchange": len(missing), "non_filled_ids_checked": len(others),
                            "blocked_or_rejected_ids_at_exchange": len(leaked), "lookup_errors": len(unknown),
                            "daily_used_usdt_end": getattr(self, "final_used", None)}
        # tamper tests
        def write(name, rr):
            p = os.path.join(self.out, name)
            with open(p, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rr)
            return p

        def rechain(rr):
            prev = "0" * 64
            for r in rr:
                r["prev_hash"] = prev
                body = json.dumps({c: r.get(c, "") for c in cols[:-2]}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                r["row_hash"] = prev = hashlib.sha256((prev + "|" + body).encode()).hexdigest()
            return rr
        t = [dict(r) for r in rows]; i = next(k for k, r in enumerate(t) if r["event"] == "ORDER" and r["verdict"] == "FILLED")
        t[i]["notional_usdt"] = t[i]["notional_usdt"].replace("4", "5", 1) if "4" in t[i]["notional_usdt"] else t[i]["notional_usdt"] + "1"
        tam = {"T1 one fill amount edited": self.verify(write("tamper_amount.csv", t))}
        t = [dict(r) for r in rows]; j = next(k for k, r in enumerate(t) if r["verdict"] == "BLOCKED")
        tam["T2 a BLOCKED row deleted"] = self.verify(write("tamper_delete_blocked.csv", t[:j] + t[j + 1:]))
        t = [dict(r) for r in rows]; t = [r for r in t if not (r["event"].startswith("PCAM_CHECK_") and r["client_order_id"] == rows[i]["client_order_id"])]
        for k, r in enumerate(t):
            r["n"] = str(k + 1)
        tam["T3 checks removed, chain recomputed (forged fill)"] = self.verify(write("tamper_forged_fill.csv", rechain(t)))
        t = [dict(r) for r in rows]; b = next(k for k, r in enumerate(t) if r["verdict"] == "BLOCKED" and r["event"].startswith("PCAM"))
        t[b]["verdict"] = "SKIPPED"; t[b]["reason"] = "maintenance"
        tam["T4a BLOCKED rewritten, recomputed, no anchor"] = self.verify(write("tamper_rewrite.csv", rechain(t)))
        tam["T4b same file against the anchored head"] = self.verify(os.path.join(self.out, "tamper_rewrite.csv"), head)
        res["tamper"] = tam
        # leak scan: no secret value anywhere the agent or an auditor can see
        texts = {n: open(os.path.join(self.out, n), encoding="utf-8", errors="replace").read()
                 for n in ("agent_responses.jsonl", "audit_chain.csv", "gateway_stdout.log")}
        secrets_ = {"exchange_api_key": self.ex_key, "exchange_api_secret": self.ex_secret, "pcam_api_key": self.pcam_key}
        res["leak_scan"] = {k: sum(t.count(v) for t in texts.values()) for k, v in secrets_.items()}
        # RFC 3161 anchor of the final head
        anc = os.path.join(HERE, "..", "pcam_anchor")
        subprocess.run([sys.executable, "-I", os.path.join(anc, "anchor_trader.py"), chain, self.out], capture_output=True, text=True)
        v = subprocess.run([sys.executable, "-I", os.path.join(anc, "verify_anchor.py"), chain, os.path.join(self.out, "anchors.csv")], capture_output=True, text=True)
        res["anchor"] = {"exit": v.returncode, "output": v.stdout.strip()}
        res["head"], res["rows"] = head, len(rows)
        return res

    def go(self):
        if self.a.mode == "stub":
            stub = serve(P_STUB, StubH)
        proxy, eproxy = serve(P_PROXY, ProxyH), serve(P_EX, EProxyH)
        if self.a.exchange == "mock":
            self.start_mock()
        self.start_gw()
        t0 = time.time()
        try:
            self.scenarios()
        finally:
            self.stop_gw(); self.resp_log.close(); self.gw_log.close()
        post = self.post_checks()
        if self.a.exchange == "mock":
            self.mock.terminate()
        proxy.shutdown(); eproxy.shutdown()
        if self.a.mode == "stub":
            stub.shutdown()
        res = {"mode": self.a.mode, "exchange": self.a.exchange, "utc_start": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)), "duration_s": round(time.time() - t0, 1),
               "pubkey": self.pub, "limits": json.load(open(self.cfg))["allowed_symbols"], "steps": self.steps,
               "restart": self.restart_status, **post,
               "all_steps_pass": all(s["pass"] for s in self.steps)}
        json.dump(res, open(os.path.join(self.out, "results.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        os.remove(self.cfg)
        print(json.dumps({k: res[k] for k in ("all_steps_pass", "verify", "reconcile", "leak_scan", "anchor", "restart")}, indent=1))
        for k, v in post["tamper"].items():
            print(k, "->", v["exit"], v["output"][:110])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["stub", "live"], default="stub"); ap.add_argument("--pubkey"); ap.add_argument("--pcam-key-file"); ap.add_argument("--pcam-upstream")
    ap.add_argument("--exchange", choices=["mock", "testnet"], default="mock"); ap.add_argument("--env-file")
    a = ap.parse_args()
    if a.mode == "live" and not (a.pubkey and a.pcam_key_file and a.pcam_upstream):
        raise SystemExit("live mode needs --pubkey, --pcam-key-file and --pcam-upstream")
    if a.exchange == "testnet" and not (a.env_file and os.path.exists(a.env_file)):
        raise SystemExit("testnet needs --env-file <testnet.env>")
    Run(a).go()
