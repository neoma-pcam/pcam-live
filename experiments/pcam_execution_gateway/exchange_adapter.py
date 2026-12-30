"""Exchange adapter for the Execution Gateway (stdlib only).

One class speaks the Binance Spot REST format (signed MARKET orders). The same code drives
  - the local mock exchange (mock_exchange.py), and
  - Binance Spot Testnet (https://testnet.binance.vision) -- only the base URL and the testnet keys change.
Only testnet / local hosts are accepted (allow-list); a real-money host is refused at start.
The API key and secret live only inside this object; they are never returned, logged or put in an error text.

Order outcome is never guessed: if the order request gets no reply, the order is looked up by its client order id.
Found -> its real fill is used. Exchange says it does not exist -> NotPlaced. Lookup also fails -> Uncertain."""
import hashlib, hmac, json, time, urllib.error, urllib.parse, urllib.request
from decimal import Decimal, ROUND_DOWN

ALLOWED_HOSTS = ("testnet.binance.vision", "127.0.0.1", "localhost")


class ExchangeError(Exception):
    """The exchange answered with an error: the order was definitely not executed."""


class NotPlaced(ExchangeError):
    """No reply to the order, and the exchange confirms no such order exists."""


class Uncertain(Exception):
    """No reply to the order and the lookup failed too: the order state is unknown."""


class _Transport(Exception):
    pass


class BinanceSpotAdapter:
    def __init__(self, base_url, api_key, api_secret, timeout=8):
        host = urllib.parse.urlparse(base_url).hostname or ""
        if host not in ALLOWED_HOSTS:
            raise SystemExit(f"refusing to start: exchange host '{host}' is not testnet/local (allowed: {', '.join(ALLOWED_HOSTS)})")
        self.base, self.timeout = base_url.rstrip("/"), timeout
        self._key, self._secret = api_key, api_secret.encode()
        self.offset_ms, self._filters = 0, {}

    def __repr__(self):
        return f"BinanceSpotAdapter({self.base}, key=<hidden>)"

    def _call(self, method, path, params=None, signed=False):
        params = dict(params or {})
        headers = {"User-Agent": "research-client/1.0"}
        if signed:
            params["timestamp"] = int(time.time() * 1000) + self.offset_ms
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
                j = json.loads(e.read())
            except Exception:
                j = {}
            err = ExchangeError(f"exchange HTTP {e.code} {str(j.get('msg', ''))[:80]}")
            err.code = j.get("code")
            raise err from None
        except Exception as e:
            raise _Transport(type(e).__name__) from None

    def _safe(self, method, path, params=None, signed=False):
        try:
            return self._call(method, path, params, signed)
        except _Transport as e:
            raise ExchangeError(f"exchange unreachable ({e})") from None

    def sync_time(self):
        t0 = time.time() * 1000
        st = self._safe("GET", "/api/v3/time")["serverTime"]
        self.offset_ms = int(st - (t0 + time.time() * 1000) / 2)
        return self.offset_ms

    def price(self, symbol):
        return float(self._safe("GET", "/api/v3/ticker/price", {"symbol": symbol})["price"])

    def filters(self, symbol):
        """stepSize, minQty, minNotional (Decimal) from exchangeInfo, cached."""
        if symbol not in self._filters:
            s = self._safe("GET", "/api/v3/exchangeInfo", {"symbol": symbol})["symbols"][0]
            f = {x["filterType"]: x for x in s["filters"]}
            lot = f.get("LOT_SIZE", {}); nt = f.get("NOTIONAL") or f.get("MIN_NOTIONAL") or {}
            self._filters[symbol] = {"step": Decimal(lot.get("stepSize", "0")), "min_qty": Decimal(lot.get("minQty", "0")),
                                     "min_notional": Decimal(nt.get("minNotional", "0"))}
        return self._filters[symbol]

    @staticmethod
    def _fill(r, reconciled=False):
        ex_qty = float(r.get("executedQty", 0)); quote = float(r.get("cummulativeQuoteQty", 0))
        return {"exchange_order_id": r.get("orderId"), "status": r.get("status"), "executed_qty": ex_qty, "quote_qty": quote,
                "avg_price": (quote / ex_qty) if ex_qty else 0.0, "reconciled": reconciled, "raw": r}

    def query(self, symbol, client_order_id):
        return self._call("GET", "/api/v3/order", {"symbol": symbol, "origClientOrderId": client_order_id}, signed=True)

    def market_order(self, symbol, side, qty_str, client_order_id):
        p = {"symbol": symbol, "side": side, "type": "MARKET", "quantity": qty_str, "newClientOrderId": client_order_id,
             "newOrderRespType": "RESULT"}
        try:
            return self._fill(self._call("POST", "/api/v3/order", p, signed=True))
        except _Transport:
            pass                                             # no reply: find out what really happened
        for _ in range(3):
            time.sleep(0.5)
            try:
                return self._fill(self.query(symbol, client_order_id), reconciled=True)
            except ExchangeError as e:
                if getattr(e, "code", None) == -2013:        # "Order does not exist."
                    raise NotPlaced("order request got no reply; exchange confirms no such order") from None
            except _Transport:
                continue
        raise Uncertain("order request got no reply and the order lookup failed")


def fmt_qty(q, step):
    """Exact decimal string of a quantity that is a multiple of step."""
    return str(q.quantize(step.normalize(), rounding=ROUND_DOWN).normalize()) if step > 0 else str(q.normalize())
