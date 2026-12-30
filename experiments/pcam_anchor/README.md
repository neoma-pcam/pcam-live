# RFC 3161 anchoring of the paper trader audit chain (2026-12-30)

- A scheduled task `PCAM_Paper_Anchor` on the enclave host (SYSTEM, every hour, 5 min limit) runs `anchor_trader.py` from a folder next to the trader folder.
  It reads `..\pcam_paper\audit_chain.csv` read-only (last complete row) and timestamps that row_hash at https://freetsa.org/tsr
  (no account, no token). Replies: `tsr\*.tsr`, log `anchors.csv`. Gateway and trader are not touched.
- Verify (needs Python 3 + openssl; `cacert.pem` / `tsa.crt` from https://freetsa.org/files/ next to the script):
  `python verify_anchor.py audit_chain.csv anchors.csv`
  -> recomputes the chain, checks each anchored row hash, `openssl ts -verify`, prints the TSA time.
- Single anchor with openssl only: `openssl ts -verify -digest <head> -in <file>.tsr -CAfile cacert.pem -untrusted tsa.crt`
- freetsa root CA SHA-256 fingerprint A6:37:9E:7C:EC:C0:5F:AA:3C:BF:07:60:13:D7:45:E3:27:BB:BA:A3:8C:0B:9A:F2:24:69:D4:70:1D:18:AA:BC
- Limits: one TSA (freetsa.org) - if it is down that hour's anchor is logged as error and the next hour retries;
  an anchor proves rows up to the anchored row existed unchanged at the TSA time, nothing about later rows.
