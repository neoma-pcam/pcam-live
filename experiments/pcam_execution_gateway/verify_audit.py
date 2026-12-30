"""Independent verifier for P-CAM audit chains. Python 3 stdlib + ed25519.py only.

  python verify_audit.py audit_chain.csv --pubkey <64 hex> [--expect-head <64 hex>]

Works for every P-CAM chain layout (Governance Proof Suite, S2-P, Execution Gateway): the row hash covers all
columns of the header except prev_hash/row_hash, so the header itself is part of what is checked.
Checks: row numbering, prev_hash links, every row_hash, every stored Ed25519 signature against --pubkey,
hardware_seal_id == SHA-256(signed payload), logged measured_us == signed value, every APPROVED row carries a
valid signed measurement, and (Execution Gateway) every FILLED order is preceded by two APPROVED P-CAM checks for
the same client_order_id. --expect-head compares the final hash with an anchor published earlier.
Exit 0 = intact, 1 = broken, 2 = usage."""
import argparse, csv, hashlib, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ed25519 import verify  # noqa: E402

REQUIRED = ["n", "event", "verdict", "measured_us", "hardware_seal_id", "ed25519_signature", "seal_payload"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chain"); ap.add_argument("--pubkey", required=True); ap.add_argument("--expect-head")
    a = ap.parse_args()
    try:
        pub = bytes.fromhex(a.pubkey.strip()); assert len(pub) == 32
    except Exception:
        print("usage error: --pubkey must be 64 hex characters"); return 2
    prev, n, sigs, verdicts, approved = "0" * 64, 0, 0, {}, {}
    with open(a.chain, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        cols = rd.fieldnames or []
        if cols[-2:] != ["prev_hash", "row_hash"] or any(c not in cols for c in REQUIRED):
            return broken(0, "-", "unexpected column layout")
        body_cols = cols[:-2]
        for row in rd:
            n += 1
            k = row["verdict"] or row["event"]; verdicts[k] = verdicts.get(k, 0) + 1
            if row["prev_hash"] != prev:
                return broken(row["n"], row["event"], "prev_hash does not match the previous row (row deleted, inserted or reordered)")
            body = json.dumps({c: row.get(c, "") for c in body_cols}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            if hashlib.sha256((prev + "|" + body).encode("utf-8")).hexdigest() != row["row_hash"]:
                return broken(row["n"], row["event"], "row content was changed (row_hash mismatch)")
            if row["n"] != str(n):
                return broken(row["n"], row["event"], f"row number {row['n']} where {n} was expected")
            if row["ed25519_signature"]:
                pl = row["seal_payload"].encode("utf-8")
                try:
                    ok = verify(pub, pl, bytes.fromhex(row["ed25519_signature"]))
                except ValueError:
                    ok = False
                if not ok:
                    return broken(row["n"], row["event"], "Ed25519 signature does not verify with the given public key")
                if not row["hardware_seal_id"].endswith("-" + hashlib.sha256(pl).hexdigest().upper()):
                    return broken(row["n"], row["event"], "hardware_seal_id != SHA-256(signed payload)")
                if f"-{float(row['measured_us']):.2f}-" not in row["seal_payload"]:
                    return broken(row["n"], row["event"], "logged measured_us differs from the signed value")
                sigs += 1
            if row["verdict"] == "APPROVED" and not row["ed25519_signature"]:
                return broken(row["n"], row["event"], "APPROVED without a signed live measurement")
            coid = row.get("client_order_id", "")
            if coid and row["verdict"] == "APPROVED" and row["event"].startswith("PCAM_CHECK_"):
                approved.setdefault(coid, set()).add(row["event"])
            if row.get("event") == "ORDER" and row["verdict"] == "FILLED":
                if approved.get(coid, set()) != {"PCAM_CHECK_1", "PCAM_CHECK_2"}:
                    return broken(row["n"], row["event"], "FILLED order without two approved P-CAM checks for the same client_order_id")
            prev = row["row_hash"]
    if a.expect_head and a.expect_head.strip().lower() != prev:
        return broken(n, "HEAD", f"final hash {prev[:16]}... differs from the anchored head {a.expect_head.strip()[:16]}... (chain rewritten or truncated)")
    print(f"OK rows={n} signatures_verified={sigs} head={prev}")
    print("verdicts:", json.dumps(verdicts, sort_keys=True))
    return 0


def broken(n, ev, why):
    print(f"BROKEN row={n} ({ev}): {why}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
