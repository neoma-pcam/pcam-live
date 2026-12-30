"""Local mock exchange in the Binance Spot REST format (stdlib only). No real market, no real money.

  python mock_exchange.py --port 18620        (binds 127.0.0.1 only)
  env MOCK_API_KEY / MOCK_API_SECRET: the only credentials it accepts (HMAC-SHA256 signed orders)

Fixed prices so tests are deterministic: BTCUSDT 94000, ETHUSDT 3300 (labelled mock prices).
Also /api/v3/time, /api/v3/exchangeInfo (BTC step 0.00001, ETH 0.0001, min 5 USDT) and signed GET /api/v3/order lookup.
Test controls (local only): POST /mock/fault {"mode": "ok"|"down"|"reject"}, GET /mock/orders."""
import argparse, hashlib, hmac, json, os, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PRICES = {"BTCUSDT": 94000.0, "ETHUSDT": 3300.0}
STATE = {"fault": "ok", "orders": [], "next_id": 1}
LOCK = threading.Lock()
KEY, SECRET = os.environ.get("MOCK_API_KEY", ""), os.environ.get("MOCK_API_SECRET", "").encode()


class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == "/api/v3/ticker/price":
            if STATE["fault"] == "down":
                return self._send(503, {"code": -1001, "msg": "mock exchange down"})
            if q.get("symbol") not in PRICES:
                return self._send(400, {"code": -1121, "msg": "Invalid symbol."})
            return self._send(200, {"symbol": q["symbol"], "price": f"{PRICES[q['symbol']]:.2f}"})
        if u.path == "/api/v3/time":
            return self._send(200, {"serverTime": int(time.time() * 1000)})
        if u.path == "/api/v3/exchangeInfo":
            sym = q.get("symbol")
            if sym not in PRICES:
                return self._send(400, {"code": -1121, "msg": "Invalid symbol."})
            step = "0.00001000" if sym == "BTCUSDT" else "0.00010000"
            return self._send(200, {"symbols": [{"symbol": sym, "status": "TRADING", "filters": [
                {"filterType": "LOT_SIZE", "minQty": step, "maxQty": "9000.00000000", "stepSize": step},
                {"filterType": "NOTIONAL", "minNotional": "5.00000000"}]}]})
        if u.path == "/api/v3/order":                      # signed lookup by client order id
            qs, sig = u.query.rsplit("&signature=", 1) if "&signature=" in u.query else (u.query, "")
            good = hmac.new(SECRET, qs.encode(), hashlib.sha256).hexdigest()
            if not KEY or self.headers.get("X-MBX-APIKEY") != KEY or not hmac.compare_digest(sig, good):
                return self._send(401, {"code": -2015, "msg": "Invalid API-key, IP, or permissions for action."})
            with LOCK:
                hit = [o for o in STATE["orders"] if o["clientOrderId"] == q.get("origClientOrderId")]
            return self._send(200, hit[0]) if hit else self._send(400, {"code": -2013, "msg": "Order does not exist."})
        if u.path == "/mock/orders":
            with LOCK:
                return self._send(200, STATE["orders"])
        self._send(404, {"msg": "not found"})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        if u.path == "/mock/fault":
            STATE["fault"] = json.loads(body or "{}").get("mode", "ok")
            return self._send(200, {"fault": STATE["fault"]})
        if u.path != "/api/v3/order":
            return self._send(404, {"msg": "not found"})
        if STATE["fault"] == "down":
            return self._send(503, {"code": -1001, "msg": "mock exchange down"})
        q, sig = body.rsplit("&signature=", 1) if "&signature=" in body else (body, "")
        good = hmac.new(SECRET, q.encode(), hashlib.sha256).hexdigest()
        if not KEY or self.headers.get("X-MBX-APIKEY") != KEY or not hmac.compare_digest(sig, good):
            return self._send(401, {"code": -2015, "msg": "Invalid API-key, IP, or permissions for action."})
        p = dict(urllib.parse.parse_qsl(q))
        if abs(int(p.get("timestamp", 0)) - time.time() * 1000) > int(p.get("recvWindow", 5000)):
            return self._send(400, {"code": -1021, "msg": "Timestamp outside recvWindow."})
        if STATE["fault"] == "reject":
            return self._send(400, {"code": -2010, "msg": "Account has insufficient balance."})
        sym, qty = p.get("symbol"), float(p.get("quantity", 0))
        if sym not in PRICES or qty <= 0 or p.get("type") != "MARKET":
            return self._send(400, {"code": -1013, "msg": "Invalid order."})
        with LOCK:
            oid = STATE["next_id"]; STATE["next_id"] += 1
            px = PRICES[sym]
            rec = {"symbol": sym, "orderId": oid, "clientOrderId": p.get("newClientOrderId", ""), "transactTime": int(time.time() * 1000),
                   "origQty": f"{qty:.8f}", "executedQty": f"{qty:.8f}", "cummulativeQuoteQty": f"{qty * px:.8f}",
                   "status": "FILLED", "type": "MARKET", "side": p.get("side"),
                   "fills": [{"price": f"{px:.2f}", "qty": f"{qty:.8f}", "commission": "0", "commissionAsset": "USDT"}]}
            STATE["orders"].append(rec)
        self._send(200, rec)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=18620)
    a = ap.parse_args()
    ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()
