"""Hourly RFC 3161 anchor of the paper trader's audit chain head (runs on the enclave host next to the trader, Python stdlib only).

Reads ../pcam_paper/audit_chain.csv READ-ONLY (last complete row), sends its row_hash (SHA-256, 32 bytes) as the
messageImprint of an RFC 3161 TimeStampReq to the public TSA https://freetsa.org/tsr, and stores the signed reply:
  tsr/<rows>_<head16>_<utc>.tsr   and one line in anchors.csv
No gateway or trader file is changed. No account, token or key is used. Verify with verify_anchor.py (openssl)."""
import csv, io, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
# optional: anchor_trader.py <chain.csv> <output dir>   (defaults: the paper trader chain, this folder)
CHAIN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "pcam_paper", "audit_chain.csv")
OUT = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else HERE
TSA = "https://freetsa.org/tsr"
LOG = os.path.join(OUT, "anchors.csv")
TSR_DIR = os.path.join(OUT, "tsr")
COLS = ["utc_request", "rows", "head", "tsa_url", "status", "tsa_gen_time", "tsr_file", "error"]


def der(tag, body):
    n = len(body)
    ln = bytes([n]) if n < 128 else (lambda b: bytes([0x80 | len(b)]) + b)(n.to_bytes((n.bit_length() + 7) // 8, "big"))
    return bytes([tag]) + ln + body


def der_int(v):
    b = v.to_bytes(max(1, (v.bit_length() + 8) // 8), "big", signed=False)
    return der(0x02, b)


SHA256_ALG = der(0x30, der(0x06, bytes.fromhex("608648016503040201")) + der(0x05, b""))


def timestamp_request(digest32, nonce):
    imprint = der(0x30, SHA256_ALG + der(0x04, digest32))
    return der(0x30, der_int(1) + imprint + der_int(nonce) + der(0x01, b"\xff"))   # certReq TRUE


def read_len(b, i):
    n = b[i]; i += 1
    if n < 0x80:
        return n, i
    k = n & 0x7F
    return int.from_bytes(b[i:i + k], "big"), i + k


def pki_status(resp):
    """TimeStampResp ::= SEQUENCE { status PKIStatusInfo SEQUENCE { status INTEGER, ...}, token ... }"""
    if resp[:1] != b"\x30":
        return None
    _, i = read_len(resp, 1)
    if resp[i] != 0x30:
        return None
    _, i = read_len(resp, i + 1)
    if resp[i] != 0x02:
        return None
    n, i = read_len(resp, i + 1)
    return int.from_bytes(resp[i:i + n], "big")


def last_complete_row():
    raw = open(CHAIN, "rb").read()
    raw = raw[: raw.rfind(b"\n") + 1]                 # ignore a row the trader may be writing right now
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    return rows[-1] if rows else None


def log(rec):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if new:
            w.writeheader()
        w.writerow({c: rec.get(c, "") for c in COLS})


def main():
    os.makedirs(TSR_DIR, exist_ok=True)
    utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rec = {"utc_request": utc, "tsa_url": TSA}
    try:
        row = last_complete_row()
        if not row:
            raise RuntimeError("chain empty")
        head = row["row_hash"].strip().lower()
        rec.update(rows=row["n"], head=head)
        req = timestamp_request(bytes.fromhex(head), int.from_bytes(os.urandom(8), "big"))
        r = urllib.request.Request(TSA, data=req, method="POST",
                                   headers={"Content-Type": "application/timestamp-query", "User-Agent": "research-client/1.0"})
        with urllib.request.urlopen(r, timeout=30) as resp:
            body = resp.read()
        st = pki_status(body)
        rec["status"] = {0: "granted", 1: "grantedWithMods"}.get(st, f"rejected({st})")
        m = re.search(rb"\x18[\x0f-\x18](\d{14}(?:\.\d+)?Z)", body)
        rec["tsa_gen_time"] = m.group(1).decode() if m else ""
        if st in (0, 1):
            name = f"{row['n']}_{head[:16]}_{utc.replace(':', '').replace('-', '')}.tsr"
            open(os.path.join(TSR_DIR, name), "wb").write(body)
            rec["tsr_file"] = "tsr/" + name
    except Exception as e:
        rec["status"] = rec.get("status") or "error"
        rec["error"] = f"{type(e).__name__}: {e}"[:200]
    log(rec)


if __name__ == "__main__":
    main()
