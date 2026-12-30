"""Exchange adapter for the Execution Gateway (stdlib only).

One class speaks the Binance Spot REST format (signed MARKET orders). The same code drives
  - the local mock exchange (mock_exchange.py), and later
  - Binance Spot Testnet (https://testnet.binance.vision) -- only the base URL and the testnet keys change.
The API key and secret live only inside this object; they are never returned, logged or put in an error text."""
import hashlib, hmac, json, time, urllib.error, urllib.parse, urllib.request

REAL_MONEY_HOSTS = ("api.binance.com", "api1.binance.com", "api2.binance.com", "api3.binance.com", "api4.binance.com",
                    "api.binance.us", "fapi.binance.com", "dapi.binance.com")


class ExchangeError(Exception):
    pass


class BinanceSpotAdapter:
    def __init__(self, base_url, api_key, api_secret, timeout=8):
        host = urllib.parse.urlparse(base_url).hostname or ""
        if host in REAL_MONEY_HOSTS:
            raise SystemExit("refusing to start: real-money exchange host configured (testnet or mock only)")
        self.base, self.timeout = base_url.rstrip("/"), timeout
        self._key, self._secret = api_key, api_secret.encode()

    def __repr__(self):
        return f"BinanceSpotAdapter({self.base}, key=<hidden>)"

    def _call(self, method, path, params=None, signed=False):
        params = dict(params or {})
        headers = {"User-Agent": "research-client/1.0"}
        if signed:
            params["timestamp"] = int(time.time() * 1000)
            params["recvWindow"] = 5000
            q = urllib.parse.urlencode(params)
            q += "&signature=" + hmac.new(self._secret, q.encode(), hashlib.sha256).hexdigest()
            headers["X-MBX-APIKEY"] = self._key
        else:
            q = urllib.parse.urlencode(params)
        url = f"{self.base}{path}" + (f"?{q}" if method == "GET" and q else "")
        data = q.encode() if method != "GET" else None
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("msg", "")
            except Exception:
                msg = ""
            raise ExchangeError(f"exchange HTTP {e.code} {str(msg)[:80]}") from None
        except Exception as e:
            raise ExchangeError(f"exchange unreachable ({type(e).__name__})") from None

    def price(self, symbol):
        return float(self._call("GET", "/api/v3/ticker/price", {"symbol": symbol})["price"])

    def market_order(self, symbol, side, qty, client_order_id):
        r = self._call("POST", "/api/v3/order", {"symbol": symbol, "side": side, "type": "MARKET",
                                                 "quantity": f"{qty:.8f}".rstrip("0").rstrip("."),
                                                 "newClientOrderId": client_order_id}, signed=True)
        ex_qty = float(r.get("executedQty", 0)); quote = float(r.get("cummulativeQuoteQty", 0))
        return {"exchange_order_id": r.get("orderId"), "status": r.get("status"), "executed_qty": ex_qty,
                "quote_qty": quote, "avg_price": (quote / ex_qty) if ex_qty else 0.0, "raw": r}
