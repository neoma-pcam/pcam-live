# P-CAM Execution Gateway prototype (2026-12-30)

Pure server interface: AI agents send order intents; the gateway alone holds the exchange keys and orders only after
risk limits and two signed P-CAM live measurements. Reports: `exec_gateway_report.html` (mock exchange) and `exec_gateway_testnet_report.html` (Binance Spot Testnet).

| File | Role |
|---|---|
| `exec_gateway.py` | the gateway (127.0.0.1 only). `POST /v1/order-intent`, `GET /v1/status`, `GET /health`. Secrets from env only |
| `exchange_adapter.py` | Binance Spot REST client (signed MARKET orders, exchange rules, time sync, lost-reply lookup). Mock or Binance Spot Testnet; only testnet/local hosts allowed |
| `mock_exchange.py` | local mock exchange in the same REST format, fixed prices, fault injection |
| `run_tests.py` | 41-step verification: `--mode stub` or `--mode live --pubkey .. --pcam-key-file .. --pcam-upstream ..`; add `--exchange testnet --env-file ..` for the testnet |
| `verify_audit.py` | chain verifier for every P-CAM chain layout (also checks: each FILLED order has two approved P-CAM checks) |
| `make_report.py` | `make_report.py [run folder] [output name]` builds a report from a run folder |
| `audit_chain.csv`, `anchors.csv`, `tsr/` | mock-exchange live-board run (34 steps): chain and its RFC 3161 anchor (verify with `../pcam_anchor/verify_anchor.py`) |
| `testnet/` | Binance Spot Testnet live-board run (41 steps): chain, anchor, tsr. Report `exec_gateway_testnet_report.html` |
| `envfile.py`, `check_testnet_keys.py` | load EXG_* secrets from a local file (names only printed); read-only testnet key check (no order) |

Limits (default config): BTCUSDT, ETHUSDT · 100 USDT per order · 1,000 USDT per UTC day · 6 intents per 60 s.
SAFE_STOP is a file in the state folder; only an operator `RESET` file next to it clears it.
`out_*` folders are local run folders (gateway log, raw responses) and are not meant for publication.
