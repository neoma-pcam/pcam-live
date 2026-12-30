# P-CAM Execution Gateway prototype (2026-12-30)

Pure server interface: AI agents send order intents; the gateway alone holds the exchange keys and orders only after
risk limits and two signed P-CAM live measurements. Report: `exec_gateway_report.html` / `.md`.

| File | Role |
|---|---|
| `exec_gateway.py` | the gateway (127.0.0.1 only). `POST /v1/order-intent`, `GET /v1/status`, `GET /health`. Secrets from env only |
| `exchange_adapter.py` | Binance Spot REST client (signed MARKET orders). Mock now, Binance Spot Testnet later (base URL + testnet keys). Real-money hosts refused |
| `mock_exchange.py` | local mock exchange in the same REST format, fixed prices, fault injection |
| `run_tests.py` | 34-step verification: `--mode stub` (signed stub P-CAM) or `--mode live --pubkey .. --pcam-key-file ..` on the enclave host |
| `verify_audit.py` | chain verifier for every P-CAM chain layout (also checks: each FILLED order has two approved P-CAM checks) |
| `make_report.py` | builds the report from `out_live/results.json` |
| `audit_chain.csv`, `anchors.csv`, `tsr/` | the live run's chain and its RFC 3161 anchor (verify with `../pcam_anchor/verify_anchor.py`) |

Limits (default config): BTCUSDT, ETHUSDT · 100 USDT per order · 1,000 USDT per UTC day · 6 intents per 60 s.
SAFE_STOP is a file in the state folder; only an operator `RESET` file next to it clears it.
`out_stub/`, `out_live/` are local run folders (gateway log, raw responses) and are not meant for publication.
