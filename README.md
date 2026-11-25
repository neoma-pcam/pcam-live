# NEOMA P-CAM v7.0.0 — 5-Node Parallel Analog HIL Cluster Gateway

> **[PAUSED — Hardware Sensor Revision (Rev.B)]** Public access to NEOMA P-CAM (/mcp and REST API) is voluntarily paused while we complete a physical analog front-end revision (Rev.B) to ensure genuine medium-coupled picosecond sensing before public release.
>
> **[일시중지 — 하드웨어 센서 보완 (Rev.B)]** NEOMA P-CAM 공개 MCP 및 API는 물리 매질을 통과한 피코초 파동이 온전히 검출되도록 수신 아날로그 프론트엔드(Rev.B)를 보완할 때까지 자발적으로 임시 중단됩니다.


[![Glama MCP Server](https://glama.ai/mcp/servers/@neoma-pcam/pcam-live/badges/card.svg)](https://glama.ai/mcp/servers/@neoma-pcam/pcam-live)
[![Listed on mcpservers.org](https://mcpservers.org/badge.svg)](https://mcpservers.org/servers/neoma-pcam/pcam-live)
[![neoma-pcam/pcam-live MCP server](https://glama.ai/mcp/servers/neoma-pcam/pcam-live/badges/score.svg)](https://glama.ai/mcp/servers/neoma-pcam/pcam-live)
[![NEOMA P-CAM Physical AI & Ising MCP on mcprush](https://mcprush.com/badge/neoma-p-cam-physical-ai-ising-mcp/score.svg)](https://mcprush.com/to/neoma-p-cam-physical-ai-ising-mcp?ref=badge)
[![Live Console (Physical 17D)](https://img.shields.io/badge/Live_Console_(Physical_17D)-10b981?style=for-the-badge)](https://neoma-pcam.github.io/pcam-live/)
[![Bio-Life Science (23D)](https://img.shields.io/badge/Bio--Life_Science_(23D_·_40_Total)-06b6d4?style=for-the-badge)](https://neoma-pcam.github.io/pcam-live/bio.html)
[![Physical Swagger Docs](https://img.shields.io/badge/Physical_Swagger_(17D)-3b82f6?style=for-the-badge)](https://api.neoma-pcam.com/docs)
[![Bio Swagger Docs](https://img.shields.io/badge/Bio_Swagger_(23D)-8b5cf6?style=for-the-badge)](https://bio.neoma-pcam.com/bio/docs)
[![Zenodo DOI](https://img.shields.io/badge/Zenodo_DOI-475569?style=for-the-badge)](https://doi.org/10.5281/zenodo.23644655)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=for-the-badge)](LICENSE)

> **v7.0.0 Architectural Milestone — 100% Real Hardware-in-the-Loop (5-Node Parallel Analog HIL):**
> NEOMA P-CAM executes **zero CPU physics substitution, zero PRNG/CPU annealing fallbacks, and zero artificial latency clamping**. Every API request drives real physical excitation on the **parallel analog HIL substrates** and a 16-bit analog measurement, reports the genuine on-chip cycle-counter settling time (`measured_us`) separately from link round-trip latency (`uart_rtt_ms`), and enforces strict **Fail-Closed HTTP 503 (`HARDWARE_MEASUREMENT_UNAVAILABLE`)** whenever hardware measurement is unavailable.

> **Embodied Brain ↔ Spine:**
> **Brain** — embodied language model on the client side that interprets the live physical state and puts it into words.
> **Spine** — 5-node P-CAM analog silicon cluster (`cluster_alive_mask 0x1f`) that performs the sub-millisecond physical equilibrium measurement (`measured_us`).
> Every `/v1/*` POST response carries a one-line `cognitive_synthesis` log of this Spine → Brain hand-off. The gateway itself runs no language model; it supplies the measured state.

## Quick Index

| Resource | Address |
| :--- | :--- |
| **Physical API (Track A, 17 domains + 5 alias routes)** | `https://api.neoma-pcam.com` |
| **Bio API (Track B, 23 domains)** | `https://bio.neoma-pcam.com` |
| **Swagger UI** | [api.neoma-pcam.com/docs](https://api.neoma-pcam.com/docs) · [bio.neoma-pcam.com/bio/docs](https://bio.neoma-pcam.com/bio/docs) |
| **OpenAPI specs** | [`openapi.json`](openapi.json) (served at `/openapi.json`) · [`openapi-bio.json`](openapi-bio.json) (served at `/bio/openapi.json`) |
| **Live hardware telemetry (public, no key)** | `GET https://api.neoma-pcam.com/v1/telemetry` |
| **Domain index** | [§3 API Domains](#3-api-domains-40-live-hil-endpoints) · [NASA B0005 benchmark](#nasa-b0005-live-benchmark-168-discharge-cycles) |
| **Language models (LLM)** | [LLM grounding and MCP](#language-model-llm-grounding) · MCP endpoint `POST https://api.neoma-pcam.com/mcp` |

### Language-Model (LLM) Grounding

P-CAM is not a language model. It gives LLMs and AI agents a source of **physically measured facts**.

- **Grounding via MCP / API:** agents call `POST /mcp` (MCP Streamable HTTP, tools `solve_nonlinear_equilibrium` and `solve_ising_optimization`) or the REST domain routes. Every answer is a live hardware measurement (`v_out_measured_v`, `measured_us`, `entropy_ent`, `ok_mask`, `routed_node`) bound to a hardware seal, so a model can cite measured values instead of generating them.
- **Hallucination control:** physical statements are taken from these measured, sealed fields. When the hardware cannot measure, the gateway returns `HTTP 503` instead of a fabricated value, so an agent never receives invented physics. This constrains hallucination about the physical state; it does not verify the model's own reasoning text.
- **Embodied state:** a client can place the measured fields into the model context as the model's embodied physical state. The encoding is done on the client side; there is no separate REST route for it.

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

### Live Hardware Status (2026-11-25)

All 43 POST `/v1/*` routes listed in `openapi.json` and `openapi-bio.json` (domain and alias routes, including `/v1/ising/solve` and `/v1/solve-universal-equilibrium`) return `HTTP 200` with live measurements and a `cognitive_synthesis` line, carrying the board UID `3c0051000c51343434393332`. **All 5 nodes measure: `cluster_alive_mask = 0x1f`** (4 worker substrates behind the hardware router + node #5, the hybrid interface/worker). Domain calls are routed 1:1 round-robin over the alive nodes, so `ok_mask` in a domain reply shows the one node that measured that request (`routed_node`, `target_channel`); `/v1/ising/solve` uses all nodes (`ok_mask 0x1f`). Hardware check on 2026-11-25: `!p` 300/300 with `ok_mask 0x1f`, `/v1/robotics/predict` 20/20 `HTTP 200` rotating #1→#2→#3→#4→#5 with `failover_skipped_nodes: []`.

### NASA B0005 Live Benchmark (168 Discharge Cycles)

All 168 discharge cycles of the unmodified NASA Ames PCoE cell **B0005** (`B0005.mat`, SHA-256 `0eae4585baf3f200c09fe24c5ab884f1889679fc75206ca1aa19da704104f0b0`) were sent through the public `POST https://api.neoma-pcam.com/v1/battery/predict` (`x-api-key`) on 2026-11-25. Raw per-cycle results: [`benchmarks/nasa_b0005_public_run.csv`](benchmarks/nasa_b0005_public_run.csv).

| Metric | Result |
| :--- | :--- |
| Requests / HTTP 200 | **168 / 168** (24.5 s total) |
| Board UID in every response | 168 / 168 (`3c0051000c51343434393332`), `ok_mask 0x10` |
| Client round trip (via Cloudflare) | median **142 ms**, p95 156 ms, max 377 ms (first call) |
| Gateway ↔ board UART round trip | ~53 ms |
| On-board settling time (`hardware_reflex_ms`) | mean 0.20 ms |
| Measured `v_out_measured_v` | 0 – 4.8 mV (mean 0.9 mV) |
| `zeta` / `damping_regime` | 0.05 on all cycles / `Underdamped` |
| Correlation with NASA SOH (92.8 % → 66.3 %) | `control_intensity` r = −0.008, `v_out` r = −0.014 |

**Scope of this benchmark:** it verifies end-to-end connectivity, authentication and latency of live hardware measurements. The endpoint does **not** return SOH or RUL predictions, and in the current single-node state the outputs do not track the NASA degradation trend, so no prediction accuracy is claimed.

---

## 1. 5-Node Parallel Analog HIL Cluster

```text
┌───────────────────────────────────────────────────────────────┐
│                      NEOMA Enclave Gateway                    │
│   REST · MCP · Swagger  │  Auth & Rate Limit  │  Fail-Closed  │
└───────────────────────────────┬───────────────────────────────┘
                                │  sealed, signed HIL link
                                ▼
┌───────────────────────────────────────────────────────────────┐
│               Deterministic Hardware Router                   │
│     1:1 round-robin routing · alive-mask health · failover    │
└───────┬───────────┬───────────┬───────────┬───────────┬───────┘
        ▼           ▼           ▼           ▼           ▼
   ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
   │ HIL     │ │ HIL     │ │ HIL     │ │ HIL     │ │ HIL     │
   │ NODE 1  │ │ NODE 2  │ │ NODE 3  │ │ NODE 4  │ │ NODE 5  │
   └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘
        5 Parallel Analog HIL Substrates  (cluster mask 0x1f)
```

### Measurement Properties

| Property | Specification |
| :--- | :--- |
| **Active HIL nodes** | 5 parallel analog HIL substrates (`HIL_NODE_1` … `HIL_NODE_5`, `ok_mask` bits `0x01` … `0x10`) |
| **Excitation** | Bounded physical excitation, software-clamped to `0.165 V – 2.805 V` |
| **Equilibrium sensing** | 16-bit single-ended analog measurement (`0..65535`), equilibrium detected at 4 consecutive reads within `<= 1.5 mV` |
| **Over-voltage protection** | Immediate excitation cutoff when the measured node voltage approaches the supply rail |
| **Hardware settling timer** | On-chip cycle counter, reported verbatim as `measured_us` (typical settling ~10 µs – 500 µs, zero minimum clamping) |
| **Link round-trip (`uart_rtt_ms`)** | Reported separately from `measured_us` (typically ~5 ms – 55 ms including the router round) |
| **64-spin Ising execution** | 5-node parallel time-division multiplexed analog sweep (12–13 spins per node; spin state set by measured `V_OUT` vs. the node baseline, zero PRNG / zero CPU annealing) |
| **Damping regime classification** | `zeta < 1.0` = `"Underdamped"`, `\|zeta - 1.0\| < 1e-4` = `"Critically Damped"`, `zeta > 1.0` = `"Overdamped"` |
| **Failure mode** | Strict **Fail-Closed `HTTP 503 HARDWARE_MEASUREMENT_UNAVAILABLE`** when the HIL link is offline or no node measures |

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

* **Interactive Track A Swagger UI (17 Industrial/Physical/Actuator Domains):** [https://api.neoma-pcam.com/docs](https://api.neoma-pcam.com/docs) ([`openapi.json`](openapi.json) | [`openapi_apimarket.json`](openapi_apimarket.json))
* **Interactive Track B Swagger UI (23 Non-Clinical Bio/Life Science Domains):** [https://bio.neoma-pcam.com/bio/docs](https://bio.neoma-pcam.com/bio/docs) ([`openapi-bio.json`](openapi-bio.json))
* **Live Web Consoles:** [Physical 17D Console (`index.html`)](https://neoma-pcam.github.io/pcam-live/) | [Bio 23D Console (`bio.html`)](https://neoma-pcam.github.io/pcam-live/bio.html)

### 2.1 Embodied Brain–Spine Architecture

| Layer | Role | Where it runs |
| :--- | :--- | :--- |
| **Brain** (embodied language model) | Interprets the live physical state and puts it into words (the measured fields are placed in the model context) | Client side — any local LM or MCP agent |
| **Spine** (5-node P-CAM analog silicon) | Sub-millisecond physical equilibrium measurement with on-chip settling time (`measured_us`) | 5 parallel analog HIL substrates behind this gateway |

Each successful `/v1/*` POST response adds one field, `cognitive_synthesis`, built only from that response's measured values, for example:

```text
[NEOMA Brain-Spine] Spine: 5-Node P-CAM HIL (mask 0x1f) 18.40us measured silicon reflex -> Brain: Battery-Energetics equilibrium state handed to embodied LM (Zero-PRNG)
```

The gateway also prints one line per request: `[BRAIN-SPINE] Spine->Brain synced | mask=0x1f | reflex=18.40us | domain=Battery-Energetics`. All other response keys are unchanged.

---

## 3. API Domains (40 Live HIL Endpoints)

### Track A — 17 Physical, Industrial, Ising & Actuator Domains
| # | Endpoint | Focus |
| :---: | :--- | :--- |
| 01 | `POST /v1/solve-universal-equilibrium` | Universal 5-node physical equilibrium excitation & damping audit |
| 02 | `POST /v1/quant/predict` | Order-book shock scalar mapping & hardware equilibrium damping |
| 03 | `POST /v1/battery/predict` | Battery thermal/C-rate scalar excitation & hardware damping |
| 04 | `POST /v1/pharma/predict` | Bioreactor shear/DO scalar excitation & hardware damping |
| 05 | `POST /v1/robotics/predict` | Joint compliance/stiffness scalar excitation |
| 06 | `POST /v1/mobility/predict` | Chassis friction/slip scalar excitation |
| 07 | `POST /v1/chemistry/predict` | Continuous reactor thermal scalar excitation |
| 08 | `POST /v1/ising/solve` | **5-Node Parallel TDM 64-Spin Analog Ising Solver** |
| 09 | `POST /v1/security/trust-gate` | Physical substrate wave-response trust attestation |
| 10 | `POST /v1/governance/audit-gate` | Hardware-signed zero-PRNG AI governance audit |
| 11 | `POST /v1/physical/datacenter-thermal` | Datacenter thermal load equilibrium |
| 12 | `POST /v1/physical/grid-stability` | Power grid frequency/inertia equilibrium |
| 13 | `POST /v1/logistics/coldchain-homeostasis` | Cold-chain thermal phase equilibrium |
| 14 | `POST /v1/semicon/thermal-twin` | Semiconductor ESC thermal digital twin |
| 15 | `POST /v1/diagnostics/actuator-health` | Actuator real-time physical health diagnostics |
| 16 | `POST /v1/prognostics/3yr-lifecycle` | Actuator 3-year lifecycle degradation telemetry |
| 17 | `POST /v1/simulation/actuator-stress-matrix` | Multi-state actuator impulse stress matrix |

**Alias routes** (same handler and response as the canonical route):

| Alias | Canonical route |
| :--- | :--- |
| `POST /v1/bioreactor-kinematics` | `/v1/pharma/predict` |
| `POST /v1/battery-energetics` | `/v1/battery/predict` |
| `POST /v1/robotic-compliance` | `/v1/robotics/predict` |
| `POST /v1/mobility-dynamics` | `/v1/mobility/predict` |
| `POST /v1/precision-synthesis` | `/v1/chemistry/predict` |

Plus `GET /v1/telemetry` (public live hardware snapshot).

### Track B — 23 Non-Clinical Bio & Life Science R&D Domains (`ZERO_PII_SCALAR_ONLY`)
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
| B09 | `POST /v1/bio/molecular-docking` | Molecular-Docking-Ising |
| B10 | `POST /v1/bio/lnp-formulation` | LNP-Formulation-Homeostasis |
| B11 | `POST /v1/bio/microfluidic-pkpd` | Microfluidic-PKPD-Twin |
| B12 | `POST /v1/bio/lyophilization-stability` | Lyophilization-Stability |
| B13 | `POST /v1/bio/neuro-modulation` | Neuro-Modulation-Sync |
| B14 | `POST /v1/bio/genomic-ising` | Genomic-CRISPR-Ising |
| B15 | `POST /v1/bio/downstream-filtration` | Downstream-TFF-Filtration |
| B16 | `POST /v1/bio/bioprinting-rheology` | Bioprinting-Scaffold-Rheology |
| B17 | `POST /v1/bio/cosmetic-emulsion` | Cosmetic-Emulsion-Stability |
| B18 | `POST /v1/bio/transdermal-delivery` | Transdermal-Delivery-Twin |
| B19 | `POST /v1/bio/fermentation-homeostasis` | Fermentation-Yeast-Homeostasis |
| B20 | `POST /v1/bio/enzyme-kinetics` | Enzyme-Kinetics-Ising |
| B21 | `POST /v1/bio/food-rheology-encapsulation` | Food-Rheology-Encapsulation |
| B22 | `POST /v1/bio/sports-biomechanics` | Sports-Biomechanics-Prognostics |
| B23 | `POST /v1/bio/equine-diagnostics` | Equine-Lameness-Diagnostics |

Track B `/v1/bio/*` responses add `"regulatory_scope": "NON_CLINICAL_RND_AND_DIGITAL_TWIN_ONLY"` and `"phi_retention": "ZERO_PII_SCALAR_ONLY"`. 17 + 23 = 40 domain entries (38 unique routes, since B04/B05 are shared with Track A).

---

## 4. Example Live HIL JSON Response

Real response captured from `POST /v1/battery/predict` on 2026-11-25 with all 5 nodes alive (`cluster_alive_mask 0x1f`; this request was routed 1:1 to worker #2, so `ok_mask` is `0x02` and only that node is in `nodes`). Every domain route returns this same structure with its own `domain` / `track`.

```json
{
  "architecture": "5-Node Parallel Analog HIL Cluster",
  "cluster_alive_mask": "0x1f",
  "cognitive_synthesis": "[NEOMA Brain-Spine] Spine: 5-Node P-CAM HIL (mask 0x1f) 310.40us measured silicon reflex -> Brain: Battery-Energetics equilibrium state handed to embodied LM (Zero-PRNG)",
  "control_intensity": 0.0002,
  "damping_regime": "Underdamped",
  "domain": "Battery-Energetics",
  "entropy_ent": 0.0004,
  "failover_skipped_nodes": [],
  "firewall_guard": "ACTIVE_GW_HMAC_GUARD",
  "hardware_reflex_ms": 0.3104,
  "hardware_seal_id": "SEAL-3c0051000c51343434393332-40D3ABBFDC7DEEB474F98007F42E1C9C2E061CB9BA35BFC1BE71D1269F022F3B",
  "mean_node_measured_us": 310.4,
  "measured_us": 310.4,
  "nodes": [
    {
      "adc_raw_16bit": 15,
      "bus_slot": "HIL_NODE_2",
      "entropy_ent": 0.0004,
      "measured_us": 310.4,
      "node_index": 1,
      "ovp_tripped": false,
      "status_code": 0,
      "target_excitation_v": 2.6483,
      "v_out_measured_v": 0.0008
    }
  ],
  "ok_mask": "0x02",
  "puf_dynamic_seal": "SEAL-PCAM-ENCLAVE-2A674341DA658E66BA02D0AD4E077E16",
  "routed_node": "HIL_NODE_2",
  "routing": "round_robin_1to1",
  "seal_popw": "SEAL-POPW-3c005100-40D3ABBFDC7DEEB474F98007F42E1C9C",
  "status": "hardware_measured_5node_hil",
  "target_channel": 1,
  "telemetry": {
    "active_nodes": 1,
    "entropy_ent": 0.0004,
    "hardware_connected": true,
    "hardware_uid": "3c0051000c51343434393332",
    "measured_us": 310.4,
    "routed_node": "HIL_NODE_2",
    "target_channel": 1,
    "uart_rtt_ms": 28.403,
    "v_out_measured_v": 0.0008
  },
  "track": "PHYSICAL_INDUSTRIAL",
  "uart_rtt_ms": 28.403,
  "v_out_measured_v": 0.0008,
  "zero_cpu_substitution": true,
  "zero_prng_deterministic": true,
  "zeta": 0.05
}
```

When the board is disconnected or no node can measure, the gateway strictly returns **`HTTP 503`** (no simulated fallback):
```json
{
  "error": "HARDWARE_MEASUREMENT_UNAVAILABLE",
  "code": 503,
  "domain": "Battery-Energetics",
  "architecture": "5-Node Parallel Analog HIL Cluster",
  "ok_mask": "0x00",
  "expected_mask": "0x1f",
  "hardware_connected": false,
  "detail": "..."
}
```

---

## 5. Repository Boundary, Security & Disclaimers

- **Public vs. Private Separation:** This public repository (`pcam-live`) holds open API specifications (`openapi*.json`), live web portals (`index.html`, `bio.html`), MCP metadata, and client SDK/examples. Enclave gateway internals, secrets (`.env`), and microcontroller firmware are maintained strictly outside public repositories (`pcam-enclave-core` & private firmware workspaces).
- **Latency Measurement Boundary:** `measured_us` reflects the genuine on-board cycle-counter excitation-to-equilibrium convergence time. `uart_rtt_ms` reflects the local HIL link round-trip latency. Public internet WAN RTT varies by client geography.
- **No Clinical or Safety-Critical Warranty:** Provided under the MIT License (`AS IS`). Track B endpoints are strictly non-clinical R&D (`ZERO_PII_SCALAR_ONLY`). Always maintain independent hardware interlocks in industrial deployments.
- **Contact:** [contact@neoma-pcam.com](mailto:contact@neoma-pcam.com) | [ceo@neoma-pcam.com](mailto:ceo@neoma-pcam.com)
