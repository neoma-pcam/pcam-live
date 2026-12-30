"""Verify RFC 3161 anchors of a P-CAM paper-trader audit chain. Needs Python 3 and the openssl command.

  python verify_anchor.py audit_chain.csv anchors.csv

For every granted anchor: (1) the chain is recomputed from genesis and row <rows> must have row_hash == anchored
head (so nothing at or before that row changed since the TSA time); (2) `openssl ts -verify` checks the TSA
signature over that head with cacert.pem + tsa.crt (freetsa.org, kept next to this script); (3) the TSA time is
read from the signed token. Exit 0 = all anchors hold, 1 = a mismatch, 2 = usage/missing files."""
import csv, hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
COLS = ["n", "t_utc", "event", "candle_utc", "price", "ema96", "trend_long", "rv16", "q80", "q95", "vol_mult",
        "target_pos", "pos_before", "pos_after", "krw", "btc", "equity_krw", "interlock", "http", "measured_us",
        "entropy_ent", "hardware_seal_id", "seal_unix_ns", "ed25519_signature", "seal_payload",
        "cognitive_synthesis", "jitter_s", "note", "prev_hash", "row_hash"]


def chain_hashes(path):
    """Recompute the chain; returns {n: row_hash} for every row that links correctly, and the first break (or None)."""
    out, prev = {}, "0" * 64
    with open(path, newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f), 1):
            body = json.dumps({c: row.get(c, "") for c in COLS[:-2]}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            h = hashlib.sha256((prev + "|" + body).encode("utf-8")).hexdigest()
            if row["prev_hash"] != prev or row["row_hash"] != h or row["n"] != str(i):
                return out, i
            out[row["n"]] = h; prev = h
    return out, None


def main():
    if len(sys.argv) < 3:
        print(__doc__); return 2
    chain, anchors = sys.argv[1], sys.argv[2]
    base = os.path.dirname(os.path.abspath(anchors))
    ca, tsa = os.path.join(HERE, "cacert.pem"), os.path.join(HERE, "tsa.crt")
    for p in (chain, anchors, ca, tsa):
        if not os.path.exists(p):
            print(f"missing file: {p}"); return 2
    hashes, brk = chain_hashes(chain)
    ok_n, bad, latest = 0, 0, None
    for a in csv.DictReader(open(anchors, newline="", encoding="utf-8")):
        if a["status"] not in ("granted", "grantedWithMods"):
            continue
        head, n = a["head"].lower(), a["rows"]
        if hashes.get(n) != head:
            why = f"chain broken at row {brk}" if brk and int(n) >= brk else "row hash differs from the anchored head"
            print(f"MISMATCH anchor {a['utc_request']} row {n}: {why}"); bad += 1; continue
        tsr = os.path.join(base, a["tsr_file"])
        v = subprocess.run(["openssl", "ts", "-verify", "-digest", head, "-in", tsr, "-CAfile", ca, "-untrusted", tsa],
                           capture_output=True, text=True)
        if "Verification: OK" not in v.stdout + v.stderr:
            print(f"MISMATCH anchor {a['utc_request']} row {n}: TSA signature does not verify"); bad += 1; continue
        t = subprocess.run(["openssl", "ts", "-reply", "-in", tsr, "-text"], capture_output=True, text=True).stdout
        tsa_time = next((l.split("Time stamp:", 1)[1].strip() for l in t.splitlines() if "Time stamp:" in l), "?")
        ok_n += 1; latest = (n, head, tsa_time)
    if brk:
        print(f"BROKEN chain at row {brk} (rows before it still match {ok_n} anchor(s))"); return 1
    if bad or not ok_n:
        print(f"FAIL anchors_ok={ok_n} mismatches={bad}" + ("" if ok_n else " (no granted anchor found)")); return 1
    print(f"OK anchors={ok_n} latest: row {latest[0]} head {latest[1][:16]}... TSA time {latest[2]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
