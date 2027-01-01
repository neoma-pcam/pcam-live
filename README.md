# NEOMA P-CAM v7.0.0 — Analog HIL Gateway

[![Glama MCP Server](https://glama.ai/mcp/servers/@neoma-pcam/pcam-live/badges/card.svg)](https://glama.ai/mcp/servers/@neoma-pcam/pcam-live)
[![Listed on mcpservers.org](https://mcpservers.org/badge.svg)](https://mcpservers.org/servers/neoma-pcam/pcam-live)
[![neoma-pcam/pcam-live MCP server](https://glama.ai/mcp/servers/neoma-pcam/pcam-live/badges/score.svg)](https://glama.ai/mcp/servers/neoma-pcam/pcam-live)
[![AWS Marketplace — Public](https://img.shields.io/badge/AWS_Marketplace-Public-FF9900?style=for-the-badge&logo=amazonwebservices&logoColor=white)](https://aws.amazon.com/marketplace/pp?sku=1jf9a5uzkidll54e6e0650xaf)
[![NEOMA P-CAM Physical AI MCP server](https://mcprush.com/badge/neoma-p-cam-analog-hil-cluster-mcp/card.svg)](https://mcprush.com/to/neoma-p-cam-analog-hil-cluster-mcp?ref=badge)
[![NEOMA P-CAM Physical AI MCP on mcprush](https://mcprush.com/badge/neoma-p-cam-analog-hil-cluster-mcp/score.svg)](https://mcprush.com/to/neoma-p-cam-analog-hil-cluster-mcp?ref=badge)
[![Live Console (Physical 16D)](https://img.shields.io/badge/Live_Console_(Physical_16D)-10b981?style=for-the-badge)](https://neoma-pcam.github.io/pcam-live/)
[![Bio-Life Science (22D)](https://img.shields.io/badge/Bio--Life_Science_(22D_·_38_Total)-06b6d4?style=for-the-badge)](https://neoma-pcam.github.io/pcam-live/bio.html)
[![Physical Swagger Docs](https://img.shields.io/badge/Physical_Swagger_(16D)-3b82f6?style=for-the-badge)](https://api.neoma-pcam.com/docs)
[![Bio Swagger Docs](https://img.shields.io/badge/Bio_Swagger_(22D)-8b5cf6?style=for-the-badge)](https://bio.neoma-pcam.com/bio/docs)
[![Zenodo DOI](https://img.shields.io/badge/Zenodo_DOI-475569?style=for-the-badge)](https://doi.org/10.5281/zenodo.23644655)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=for-the-badge)](LICENSE)

> **v7.0.0 Architectural Milestone — 100% Real Hardware-in-the-Loop:**
> NEOMA P-CAM executes **zero CPU physics substitution, zero PRNG/CPU annealing fallbacks, and zero artificial latency clamping**. Every API request drives real physical excitation on **live analog HIL hardware** and a 16-bit analog measurement, reports the genuine on-chip cycle-counter settling time (`measured_us`) separately from link round-trip latency (`uart_rtt_ms`), and enforces strict **Fail-Closed HTTP 503 (`HARDWARE_MEASUREMENT_UNAVAILABLE`)** whenever hardware measurement is unavailable.

> **Embodied Brain ↔ Spine:**
> **Brain** — embodied language model on the client side that interprets the live physical state and puts it into words.
> **Spine** — P-CAM analog silicon hardware that performs the sub-millisecond physical equilibrium measurement (`measured_us`).
> Every `/v1/*` POST response carries a one-line `cognitive_synthesis` log of this Spine → Brain hand-off. The gateway itself runs no language model; it supplies the measured state.

## Quick Index

| Resource | Address |
| :--- | :--- |
| **AWS Marketplace (Public)** | [NEOMA P-CAM on AWS Marketplace](https://aws.amazon.com/marketplace/pp?sku=1jf9a5uzkidll54e6e0650xaf) · Product ID `prod-3co2hw6gj4e6c` · [how to subscribe](#subscribe-via-aws-marketplace) |
| **Physical API (Track A, 16 domains + 5 alias routes)** | `https://api.neoma-pcam.com` |
| **Bio API (Track B, 22 domains)** | `https://bio.neoma-pcam.com` |
| **Swagger UI** | [api.neoma-pcam.com/docs](https://api.neoma-pcam.com/docs) · [bio.neoma-pcam.com/bio/docs](https://bio.neoma-pcam.com/bio/docs) |
| **OpenAPI specs** | [`openapi.json`](openapi.json) (served at `/openapi.json`) · [`openapi-bio.json`](openapi-bio.json) (served at `/bio/openapi.json`) |
| **Live hardware telemetry (public, no key)** | `GET https://api.neoma-pcam.com/v1/telemetry` |
| **Domain index** | [§3 API Domains](#3-api-domains-38-live-hil-endpoints) · [NASA B0005 benchmark](#nasa-b0005-live-benchmark-168-discharge-cycles) |
| **AI Governance Proof Suite (S1–S4 PASS)** | [Report](https://neoma-pcam.github.io/pcam-live/experiments/pcam_ai_governance_demo/governance_proof_report.html) · anchor head `97c4c7b8…` · [verify it yourself](#ai-governance-proof-suite-s1s4-pass) |
| **S2-P real cable-pull test (PASS)** | Cable out → HTTP 503 detected in 1.01 s, 11/11 forced orders blocked, resumed only after operator reset · [`audit_chain_physical.csv`](experiments/pcam_ai_governance_demo/audit_chain_physical.csv) anchor `0c9ca77d…` |
| **Execution Gateway one-pager (EN, PDF)** | [NEOMA_PCAM_Execution_Gateway_OnePager.pdf](https://neoma-pcam.github.io/pcam-live/experiments/pcam_governance_pitch/NEOMA_PCAM_Execution_Gateway_OnePager.pdf) — hosted API only, no hardware sales |
| **Execution Gateway prototype (34/34 PASS, live board)** | [Report](https://neoma-pcam.github.io/pcam-live/experiments/pcam_execution_gateway/exec_gateway_report.html) — agents send intents only, gateway holds exchange keys, risk limits + dual P-CAM check, 0 blocked orders reached the exchange · [`audit_chain.csv`](experiments/pcam_execution_gateway/audit_chain.csv) anchor `53a90053…` |
| **Execution Gateway on Binance Spot Testnet (41/41 PASS)** | [Report](https://neoma-pcam.github.io/pcam-live/experiments/pcam_execution_gateway/exec_gateway_testnet_report.html) — live board + testnet: 17/17 fills matched at the exchange, 0/21 blocked or rejected orders reached it, lost-reply reconciliation (F1–F3) · [`testnet/audit_chain.csv`](experiments/pcam_execution_gateway/testnet/audit_chain.csv) anchor `e09de3d9…` |
| **RFC 3161 anchor verifier** | [`experiments/pcam_anchor`](experiments/pcam_anchor) — hourly freetsa.org timestamps of the audit-chain head · `python verify_anchor.py audit_chain.csv anchors.csv` |
| **Language models (LLM)** | [LLM grounding and MCP](#language-model-llm-grounding) · MCP endpoint `POST https://api.neoma-pcam.com/mcp` |

### Language-Model (LLM) Grounding

P-CAM is not a language model. It gives LLMs and AI agents a source of **physically measured facts**.

- **Grounding via MCP / API:** agents call `POST /mcp` (MCP Streamable HTTP, tool `solve_nonlinear_equilibrium`) or the REST domain routes. Every answer is a live hardware measurement (`v_out_measured_v`, `measured_us`, `entropy_ent`, `ok_mask`, `routed_node`) bound to a hardware seal, so a model can cite measured values instead of generating them.
- **Hallucination control:** physical statements are taken from these measured, sealed fields. When the hardware cannot measure, the gateway returns `HTTP 503` instead of a fabricated value, so an agent never receives invented physics. This constrains hallucination about the physical state; it does not verify the model's own reasoning text.
- **Embodied state:** a client can place the measured fields into the model context as the model's embodied physical state. The encoding is done on the client side; there is no separate REST route for it.
- **First-pass diagnosis:** every successful measurement also carries `diagnosis` (derived, unsealed): a rule-based `state` (`HEALTHY` / `ATTENTION` / `DEGRADED`), codes with the measured values they were decided from, a one-line `summary` and allowed `next_steps`. A model can answer in three parts (initial diagnosis, plain explanation, next step) from these fields alone. The MCP server returns the same guidance in `initialize.instructions` and the prompt `pcam_diagnose`; code table in [llms.txt](llms.txt).

### Authentication

Every `POST` endpoint requires an API key on the public hosts; `GET /v1/telemetry` is public.

| Header | Accepted on |
| :--- | :--- |
| `x-api-key: <KEY>` (recommended) | all `POST` routes |
| `x-neoma-api-key: <KEY>` or `Authorization: Bearer <KEY>` | all `POST` routes |
| `x-neoma-bio-api-key: <BIO_KEY>` | `/v1/bio/*` routes only |

```bash
curl -X POST https://api.neoma-pcam.com/v1/battery/predict \
  -H "Content-Type: application/json" -H "x-api-key: $NEOMA_API_KEY" \
  -d '{"flux_potential_v": 0.92, "gradient_velocity": 0.2, "gradient_acceleration": 0.1, "active_strain": 1.0}'
```

Missing or invalid key → `HTTP 401 {"error":"UNAUTHORIZED","code":401,...}`. Any JSON body is accepted: its numeric scalars are mapped onto the hardware excitation channels.

### Subscribe via AWS Marketplace

NEOMA P-CAM is publicly listed on **AWS Marketplace** as a SaaS product (seller: DolOveneed; Product ID `prod-3co2hw6gj4e6c`):
**https://aws.amazon.com/marketplace/pp?sku=1jf9a5uzkidll54e6e0650xaf**

1. Choose **View purchase options** → subscribe, then **Set up your account**. AWS sends you to `https://api.neoma-pcam.com/aws-marketplace/register`, which shows your API key (`neoma_aws_…`).
2. Send the key as `x-api-key` (or `Authorization: Bearer`) on any REST route or on `POST /mcp`:

```bash
curl -X POST https://api.neoma-pcam.com/v1/solve-universal-equilibrium \
  -H "Content-Type: application/json" -H "x-api-key: $NEOMA_AWS_KEY" \
  -d '{"flux_potential_v": 0.92, "gradient_velocity": 0.2, "gradient_acceleration": 0.1, "active_strain": 1.0}'
```

3. **Billing:** USD 0.02 per successful hardware measurement (dimension `measurements`), billed by AWS on your AWS invoice. `HTTP 503` (no measurement), `401` and `429` are never billed.
4. **Lost or exposed key:** open the page again with **Set up your account** to see your current key, and use **Reissue API key** there to replace it; the old key stops working at once. The key ends when the subscription ends.

Terms: [api.neoma-pcam.com/terms](https://api.neoma-pcam.com/terms) · Privacy: [api.neoma-pcam.com/privacy](https://api.neoma-pcam.com/privacy) · Support and service levels: [api.neoma-pcam.com/support](https://api.neoma-pcam.com/support)

### Live Hardware Status

All 41 POST `/v1/*` routes listed in `openapi.json` and `openapi-bio.json` return `HTTP 200` with live measurements and a `cognitive_synthesis` line, carrying the board UID `450034001751333332343933`; the response examples in the OpenAPI files are real responses captured on 2026-12-14. When no valid hardware measurement can be taken, calls fail closed with `HTTP 503`; current status: [`/health`](https://api.neoma-pcam.com/health).

Some response identifiers are fixed strings kept for client compatibility and do not describe the deployed hardware: `status` = `"hardware_measured_5node_hil"`, the `seal_payload` prefix `HIL5-`, and `expected_mask` = `"0x1f"` in `HTTP 503` bodies.

### NASA B0005 Live Benchmark (168 Discharge Cycles)

All 168 discharge cycles of the unmodified NASA Ames PCoE cell **B0005** (`B0005.mat`, SHA-256 `0eae4585baf3f200c09fe24c5ab884f1889679fc75206ca1aa19da704104f0b0`) were sent one by one through the public `POST https://api.neoma-pcam.com/v1/battery/predict` (`x-api-key`) on 2026-12-14 (23:19 UTC). Each request carries the four boundary scalars derived from the last three samples before the 2.7 V cutoff (see [`benchmarks/nasa_b0005_live_benchmark.py`](benchmarks/nasa_b0005_live_benchmark.py)). Raw per-cycle results: [`benchmarks/nasa_b0005_v7_3node_run.csv`](benchmarks/nasa_b0005_v7_3node_run.csv).

| Metric | Result |
| :--- | :--- |
| Requests / HTTP 200 | **168 / 168** (24.8 s total, sequential) |
| Board UID in every response | 168 / 168 (`450034001751333332343933`) |
| Client round trip (via Cloudflare) | median **152 ms**, p95 164 ms, max 390 ms (first call) |
| Gateway ↔ board UART round trip (`uart_rtt_ms`) | median 30.8 ms |
| On-board settling time (`measured_us`) | all: median **538 µs**, mean 849 µs |
| Measured `v_out_measured_v` | 0 – 22.6 mV (mean 13.2 mV) |
| `zeta` / `damping_regime` | 0.0003 – 0.041 (median 0.001) / `RESONANT_UNDERDAMPED` on all 168 |
| Correlation with NASA SOH (92.8 % → 66.3 %) | `v_out` r = −0.061, `control_intensity` r = −0.061, `measured_us` r = 0.038, `zeta` r = 0.066 |

**Scope of this benchmark:** it verifies end-to-end connectivity, authentication, routing and latency of live hardware measurements. The endpoint does **not** return SOH or RUL predictions, and the outputs do not track the NASA degradation trend (all |r| < 0.07); the spread in `v_out` and settling time comes from the hardware and its drive levels, not from the battery data. No prediction accuracy is claimed.

> **Historical note:** an earlier run on 2026-11-25 ([`benchmarks/nasa_b0005_public_run.csv`](benchmarks/nasa_b0005_public_run.csv), kept unchanged) used an earlier board (response UID `3c0051000c51343434393332`): 168 / 168 `HTTP 200`, median round trip 142 ms, `v_out` 0 – 4.8 mV, SOH correlation |r| < 0.02. That board's receive-path detector diode (D6) was later found damaged and the board was retired, so those readings may not reflect a healthy receive path.

### AI Governance Proof Suite (S1–S4 PASS)

Reproducible test of a fail-closed approval interlock for an autonomous trading agent (paper orders only), run on 2026-12-30 against the live gateway route `/v1/governance/audit-gate`: S1 live signed approval 10/10, S2 fail-closed 0/13 bypasses, S3 forged / stale / replayed / attacker-key seals 6/6 rejected, S4 deleted or edited audit rows located by an independent verifier. Report: [`governance_proof_report.html`](https://neoma-pcam.github.io/pcam-live/experiments/pcam_ai_governance_demo/governance_proof_report.html) ([Markdown](experiments/pcam_ai_governance_demo/governance_proof_report.md)), including its scope and limits. Anchored final hash of [`audit_chain.csv`](experiments/pcam_ai_governance_demo/audit_chain.csv) (34 rows): `97c4c7b86f8f71947b9aef621e6eba98a0169a0ce36ab3d28100f2b4bed81d0d`.

Verify independently (Python 3 standard library only; the public key is fetched from the public telemetry endpoint), from `experiments/pcam_ai_governance_demo/`:

```bash
curl -s https://api.neoma-pcam.com/v1/telemetry | python3 -c "import sys,json;print(json.load(sys.stdin)['signing_public_key_ed25519'])" | xargs -I{} python3 verify_audit.py audit_chain.csv --pubkey {} --expect-head 97c4c7b86f8f71947b9aef621e6eba98a0169a0ce36ab3d28100f2b4bed81d0d
```

---

## 1. Analog HIL Hardware

```text
┌───────────────────────────────────────────────────────────────┐
│                      NEOMA Enclave Gateway                    │
│   REST · MCP · Swagger  │  Auth & Rate Limit  │  Fail-Closed  │
└───────────────────────────────┬───────────────────────────────┘
                                │  sealed, signed HIL link
                                ▼
┌───────────────────────────────────────────────────────────────┐
│                    Analog HIL Hardware                        │
│  bounded excitation · 16-bit measurement · on-chip timer      │
└───────────────────────────────────────────────────────────────┘
```

### Measurement Properties

| Property | Specification |
| :--- | :--- |
| **Excitation** | Bounded physical excitation, software-clamped to `0.165 V – 2.805 V` |
| **Equilibrium sensing** | 16-bit single-ended analog measurement (`0..65535`), equilibrium detected at 4 consecutive reads within `<= 1.5 mV` |
| **Over-voltage protection** | Immediate excitation cutoff when the measured voltage approaches the supply rail |
| **Hardware settling timer** | On-chip cycle counter, reported verbatim as `measured_us` (single-shot settling median ≈ 0.54 ms; individual readings ≈ 0.01 ms – 2.0 ms, zero minimum clamping); a reading that does not settle ends at the 2,000 µs settling window and is reported as measured |
| **Link round-trip (`uart_rtt_ms`)** | Reported separately from `measured_us` (single measurements ≈ 5–33 ms depending on the link path) |
| **Damping regime classification** | `zeta < 1.0` = `"Underdamped"`, `\|zeta - 1.0\| < 1e-4` = `"Critically Damped"`, `zeta > 1.0` = `"Overdamped"` |
| **Failure mode** | Strict **Fail-Closed `HTTP 503 HARDWARE_MEASUREMENT_UNAVAILABLE`** when the HIL link is offline or no valid measurement can be taken |

---

## 2. Hosted MCP Server (`Streamable HTTP`)

```json
{
  "mcpServers": {
    "neoma-pcam": {
      "url": "https://api.neoma-pcam.com/mcp",
      "headers": {
        "x-neoma-api-key": "<YOUR_NEOMA_API_KEY>"
      }
    }
  }
}
```

* **Auth:** the same key as `Authorization: Bearer <KEY>`, `x-api-key` or `x-neoma-api-key`. Only `tools/call` needs it; `initialize`, `tools/list` and the prompts are public. There is no OAuth, so use a client that can send a static header (Claude API MCP connector, OpenAI Responses/Agents SDK, Cursor, LangChain MCP adapters, the official MCP SDKs).
* **Discovery:** [`/.well-known/mcp.json`](https://api.neoma-pcam.com/.well-known/mcp.json) (also `/.well-known/mcp/server-card.json`) and [`/llms.txt`](https://api.neoma-pcam.com/llms.txt). Registry entry: [`server.json`](server.json).

* **Interactive Track A Swagger UI (16 Industrial/Physical/Actuator Domains):** [https://api.neoma-pcam.com/docs](https://api.neoma-pcam.com/docs) ([`openapi.json`](openapi.json) | [`openapi_apimarket.json`](openapi_apimarket.json))
* **Interactive Track B Swagger UI (22 Non-Clinical Bio/Life Science Domains):** [https://bio.neoma-pcam.com/bio/docs](https://bio.neoma-pcam.com/bio/docs) ([`openapi-bio.json`](openapi-bio.json))
* **Live Web Consoles:** [Physical 17D Console (`index.html`)](https://neoma-pcam.github.io/pcam-live/) | [Bio 23D Console (`bio.html`)](https://neoma-pcam.github.io/pcam-live/bio.html)

### 2.1 Embodied Brain–Spine Architecture

| Layer | Role | Where it runs |
| :--- | :--- | :--- |
| **Brain** (embodied language model) | Interprets the live physical state and puts it into words (the measured fields are placed in the model context) | Client side — any local LM or MCP agent |
| **Spine** (P-CAM analog silicon hardware) | Sub-millisecond physical equilibrium measurement with on-chip settling time (`measured_us`) | Live analog HIL hardware behind this gateway |

Each successful `/v1/*` POST response adds one field, `cognitive_synthesis`, built only from that response's measured values, for example:

```text
[NEOMA Brain-Spine] Spine: P-CAM HIL (mask <cluster_alive_mask>) 18.40us measured silicon reflex -> Brain: Battery-Energetics equilibrium state handed to embodied LM (Zero-PRNG)
```

The gateway also prints one line per request: `[BRAIN-SPINE] Spine->Brain synced | mask=<cluster_alive_mask> | reflex=18.40us | domain=Battery-Energetics`. All other response keys are unchanged.

---

## 3. API Domains (38 Live HIL Endpoints)

### Track A — 16 Physical, Industrial & Actuator Domains
| # | Endpoint | Focus |
| :---: | :--- | :--- |
| 01 | `POST /v1/solve-universal-equilibrium` | Universal physical equilibrium excitation & damping audit |
| 02 | `POST /v1/quant/predict` | Order-book shock scalar mapping & hardware equilibrium damping |
| 03 | `POST /v1/battery/predict` | Battery thermal/C-rate scalar excitation & hardware damping |
| 04 | `POST /v1/pharma/predict` | Bioreactor shear/DO scalar excitation & hardware damping |
| 05 | `POST /v1/robotics/predict` | Joint compliance/stiffness scalar excitation |
| 06 | `POST /v1/mobility/predict` | Chassis friction/slip scalar excitation |
| 07 | `POST /v1/chemistry/predict` | Continuous reactor thermal scalar excitation |
| 08 | `POST /v1/security/trust-gate` | Physical substrate wave-response trust attestation |
| 09 | `POST /v1/governance/audit-gate` | Hardware-signed zero-PRNG AI governance audit |
| 10 | `POST /v1/physical/datacenter-thermal` | Datacenter thermal load equilibrium |
| 11 | `POST /v1/physical/grid-stability` | Power grid frequency/inertia equilibrium |
| 12 | `POST /v1/logistics/coldchain-homeostasis` | Cold-chain thermal phase equilibrium |
| 13 | `POST /v1/semicon/thermal-twin` | Semiconductor ESC thermal digital twin |
| 14 | `POST /v1/diagnostics/actuator-health` | Actuator real-time physical health diagnostics |
| 15 | `POST /v1/prognostics/3yr-lifecycle` | Actuator 3-year lifecycle degradation telemetry |
| 16 | `POST /v1/simulation/actuator-stress-matrix` | Multi-state actuator impulse stress matrix |

**Alias routes** (same handler and response as the canonical route):

| Alias | Canonical route |
| :--- | :--- |
| `POST /v1/bioreactor-kinematics` | `/v1/pharma/predict` |
| `POST /v1/battery-energetics` | `/v1/battery/predict` |
| `POST /v1/robotic-compliance` | `/v1/robotics/predict` |
| `POST /v1/mobility-dynamics` | `/v1/mobility/predict` |
| `POST /v1/precision-synthesis` | `/v1/chemistry/predict` |

Plus `GET /v1/telemetry` (public live hardware snapshot).

### Track B — 22 Non-Clinical Bio & Life Science R&D Domains (`ZERO_PII_SCALAR_ONLY`)
| # | Endpoint | `domain` in response |
| :---: | :--- | :--- |
| B01 | `POST /v1/bio/rehab-homeostasis` | Rehab-Homeostasis |
| B02 | `POST /v1/bio/physiological-twin` | Physiological-Twin |
| B03 | `POST /v1/bio/prognostic-synthesis` | Prognostic-Synthesis |
| B04 | `POST /v1/pharma/predict` | Pharma-Bioreactor (shared with Track A) |
| B05 | `POST /v1/chemistry/predict` | Precision-Chemistry (shared with Track A) |
| B06 | `POST /v1/bio/stemcell-thermal` | StemCell-Isothermal |
| B07 | `POST /v1/bio/cryo-homeostasis` | Cryo-Homeostasis |
| B08 | `POST /v1/bio/agtech-seed-thermal` | AgTech-Seed-Thermal |
| B09 | `POST /v1/bio/molecular-docking` | Molecular-Docking |
| B10 | `POST /v1/bio/lnp-formulation` | LNP-Formulation-Homeostasis |
| B11 | `POST /v1/bio/microfluidic-pkpd` | Microfluidic-PKPD-Twin |
| B12 | `POST /v1/bio/lyophilization-stability` | Lyophilization-Stability |
| B13 | `POST /v1/bio/neuro-modulation` | Neuro-Modulation-Sync |
| B14 | `POST /v1/bio/downstream-filtration` | Downstream-TFF-Filtration |
| B15 | `POST /v1/bio/bioprinting-rheology` | Bioprinting-Scaffold-Rheology |
| B16 | `POST /v1/bio/cosmetic-emulsion` | Cosmetic-Emulsion-Stability |
| B17 | `POST /v1/bio/transdermal-delivery` | Transdermal-Delivery-Twin |
| B18 | `POST /v1/bio/fermentation-homeostasis` | Fermentation-Yeast-Homeostasis |
| B19 | `POST /v1/bio/enzyme-kinetics` | Enzyme-Kinetics |
| B20 | `POST /v1/bio/food-rheology-encapsulation` | Food-Rheology-Encapsulation |
| B21 | `POST /v1/bio/sports-biomechanics` | Sports-Biomechanics-Prognostics |
| B22 | `POST /v1/bio/equine-diagnostics` | Equine-Lameness-Diagnostics |

Track B `/v1/bio/*` responses add `"regulatory_scope": "NON_CLINICAL_RND_AND_DIGITAL_TWIN_ONLY"` and `"phi_retention": "ZERO_PII_SCALAR_ONLY"`. 16 + 22 = 38 domain entries (36 unique routes, since B04/B05 are shared with Track A).

---

## 4. Example Live HIL JSON Response

Real response captured from `POST /v1/battery/predict` on 2026-12-14, shown unedited (hardware fields such as `cluster_alive_mask` and `nodes` reflect the hardware at capture time). Every domain route returns this same structure with its own `domain` / `track`.

```json
{
  "architecture": "5-Node Parallel Analog HIL Cluster",
  "cluster_alive_mask": "0x13",
  "cognitive_synthesis": "[NEOMA Brain-Spine] Spine: 5-Node P-CAM HIL (mask 0x13) 1785.60us measured silicon reflex -> Brain: Battery-Energetics equilibrium state handed to embodied LM (Zero-PRNG)",
  "control_intensity": 0.0025,
  "coupling_regime": "WAVE_RESONANCE_COUPLED",
  "damping_regime": "RESONANT_UNDERDAMPED",
  "dielectric_charge_uv": 8308.54,
  "domain": "Battery-Energetics",
  "ed25519_signature": "7cb1dfd2038a7a4bccb5e6a00250090d525ddefde88b1264cee627f34ed49629acba596bb37103e0c98994202a48f8d9dca4d4e085843eb0f9fd26ce750d4d0e",
  "effective_capacitance_pf": 282.4319,
  "effective_resistance_kohm": 0.0011,
  "effective_resonant_freq_hz": 299999.987,
  "entropy_ent": 0.0007,
  "f_carrier_hz": 300000.0,
  "failover_skipped_nodes": [],
  "firewall_guard": "ACTIVE_GW_HMAC_GUARD",
  "freq_shift_hz": -0.013,
  "gw_hmac_seal": "SEAL-PCAM-ENCLAVE-96FB1268CD476AD27CAB28A78447364B",
  "hardware_reflex_ms": 1.7856,
  "hardware_seal_id": "SEAL-450034001751333332343933-11188C6A735A45F3636E1997DF2B6AFE9E62F597BF91A80840B032CDF1ADCA3A",
  "mean_node_measured_us": 1785.6,
  "measured_us": 1785.6,
  "measurement_excluded_nodes": [],
  "nodes": [
    {
      "adc_raw_16bit": 165,
      "bus_slot": "HIL_NODE_1",
      "entropy_ent": 0.0007,
      "measured_us": 1785.6,
      "node_index": 0,
      "ovp_tripped": false,
      "status_code": 0,
      "target_excitation_v": 2.376,
      "v_out_measured_v": 0.0083
    }
  ],
  "ok_mask": "0x01",
  "puf_dynamic_seal": "SEAL-PCAM-ENCLAVE-96FB1268CD476AD27CAB28A78447364B",
  "resonance_q_index": 1681.7112,
  "routed_node": "HIL_NODE_1",
  "routing": "round_robin_1to1",
  "seal_payload": "HIL5-Battery-Energetics-450034001751333332343933-120-1797247007792774200-0.0083-0.0007-1785.60-165-HIL_NODE_1-2.3760",
  "seal_popw": "SEAL-POPW-45003400-11188C6A735A45F3636E1997DF2B6AFE",
  "seal_seq": 120,
  "seal_unix_ns": "1797247007792774200",
  "signing_public_key_ed25519": "f28c8e2819f411a2ddf357cac199e65b37a1419cda9d385ad60025d5be3e2ba3",
  "status": "hardware_measured_5node_hil",
  "target_channel": 0,
  "telemetry": {
    "active_nodes": 1,
    "entropy_ent": 0.0007,
    "hardware_connected": true,
    "hardware_uid": "450034001751333332343933",
    "measured_us": 1785.6,
    "routed_node": "HIL_NODE_1",
    "target_channel": 0,
    "uart_rtt_ms": 32.544,
    "v_out_measured_v": 0.0083
  },
  "track": "PHYSICAL_INDUSTRIAL",
  "uart_rtt_ms": 32.544,
  "v_out_measured_v": 0.0083,
  "zero_cpu_substitution": true,
  "zero_prng_deterministic": true,
  "zeta": 0.000297
}
```

When the hardware is disconnected or cannot measure, the gateway strictly returns **`HTTP 503`** (no simulated fallback):
```json
{
  "error": "HARDWARE_MEASUREMENT_UNAVAILABLE",
  "code": 503,
  "domain": "Battery-Energetics",
  "ok_mask": "0x00",
  "hardware_connected": false,
  "detail": "..."
}
```

(Abbreviated; the full body also carries `architecture` and `expected_mask`.)

---

## 5. Repository Boundary, Security & Disclaimers

- **Public vs. Private Separation:** This public repository (`pcam-live`) holds open API specifications (`openapi*.json`), live web portals (`index.html`, `bio.html`), legal pages, MCP metadata, and client SDK/examples. Enclave gateway internals (including the AWS / Azure / Google Cloud Marketplace integration), secrets (`.env`), cloud credentials, signing keys, subscriber records and microcontroller firmware are maintained strictly outside public repositories (`pcam-enclave-core` & private firmware workspaces).
- **Zero-Storage of request data (Stateless Pass-through):** request bodies are processed in memory to drive one measurement and are never written to disk, logged or used for training. The API needs no personal data, and Track B is scalar-only (`ZERO_PII_SCALAR_ONLY`). The only stored items are those a paid subscription requires: the marketplace subscriber record (account / license identifiers, issued key, status, and a contact e-mail only if the customer enters one) and per-subscriber measurement counts until they are reported to the marketplace for billing. Details and retention: [Privacy Policy](https://api.neoma-pcam.com/privacy).
- **Latency Measurement Boundary:** `measured_us` reflects the genuine on-board cycle-counter excitation-to-equilibrium convergence time. `uart_rtt_ms` reflects the local HIL link round-trip latency (measured 15 Dec 2026: ≈ 5–35 ms for single measurements). Single-shot settling is sub-millisecond typical (median ≈ 0.54 ms). Public internet WAN RTT varies by client geography.
- **No Clinical or Safety-Critical Warranty:** Provided under the MIT License (`AS IS`). Track B endpoints are strictly non-clinical R&D (`ZERO_PII_SCALAR_ONLY`). Always maintain independent hardware interlocks in industrial deployments.
- **Contact:** [contact@neoma-pcam.com](mailto:contact@neoma-pcam.com) | [ceo@neoma-pcam.com](mailto:ceo@neoma-pcam.com)
