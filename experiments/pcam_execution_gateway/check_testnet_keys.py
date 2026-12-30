"""Read-only check of the Binance Spot Testnet keys. Places NO order.

  python check_testnet_keys.py <path to testnet.env>

Prints only: which variables are set and their lengths, the testnet server time offset, and whether a signed
read-only account request (GET /api/v3/account) is accepted, with the testnet balances of USDT, BTC, ETH.
Key and secret values are never printed."""
import hashlib, hmac, json, os, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import envfile  # noqa: E402

BASE = "https://testnet.binance.vision"


def get(path, params=None, signed=False):
    params = dict(params or {}); headers = {"User-Agent": "research-client/1.0"}
    if signed:
        params.update(timestamp=int(time.time() * 1000), recvWindow=5000)
        q = urllib.parse.urlencode(params)
        q += "&signature=" + hmac.new(os.environ["EXG_EXCHANGE_API_SECRET"].encode(), q.encode(), hashlib.sha256).hexdigest()
        headers["X-MBX-APIKEY"] = os.environ["EXG_EXCHANGE_API_KEY"]
    else:
        q = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{BASE}{path}" + (f"?{q}" if q else ""), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except Exception:
            return e.code, None
    except Exception as e:
        return 0, {"msg": type(e).__name__}


def main():
    if len(sys.argv) < 2 or not os.path.exists(sys.argv[1]):
        print(__doc__); return 2
    names = envfile.load(sys.argv[1])
    for k in ("EXG_EXCHANGE_API_KEY", "EXG_EXCHANGE_API_SECRET"):
        print(f"{k}: {'set, length ' + str(len(os.environ[k])) if k in names else 'EMPTY'}")
    if not all(k in names for k in ("EXG_EXCHANGE_API_KEY", "EXG_EXCHANGE_API_SECRET")):
        print("fill both values in the file, then run again"); return 1
    c, t = get("/api/v3/time")
    if c != 200:
        print(f"testnet unreachable (HTTP {c})"); return 1
    print(f"testnet reachable, clock offset {t['serverTime'] - int(time.time() * 1000)} ms")
    c, acc = get("/api/v3/account", signed=True)
    if c != 200:
        print(f"signed account request refused: HTTP {c} {(acc or {}).get('code', '')} {(acc or {}).get('msg', '')}"[:160]); return 1
    bal = {b["asset"]: b["free"] for b in acc.get("balances", []) if b["asset"] in ("USDT", "BTC", "ETH")}
    print(f"keys accepted (canTrade={acc.get('canTrade')}); testnet balances: {json.dumps(bal)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
