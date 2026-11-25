# NEOMA P-CAM v7.0.0 — 5-Node Parallel Analog HIL Cluster Gateway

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
> NEOMA P-CAM executes **zero CPU physics substitution, zero PRNG/CPU annealing fallbacks, and zero artificial latency clamping**. Every API request drives real physical excitation on the **STM32H743 analog substrates** (`PA8` 300 kHz PWM → `PA1` 16-bit ADC1_INP17), reports genuine `DWT->CYCCNT` (480 MHz, 2.083 ns/tick) settling time (`measured_us`) separately from UART round-trip latency (`uart_rtt_ms`), and enforces strict **Fail-Closed HTTP 503 (`HARDWARE_MEASUREMENT_UNAVAILABLE`)** whenever hardware measurement is unavailable.

> **Embodied Brain ↔ Spine:**
> **Brain** — embodied language model (client side: [`pcam_live_q12.py`](pcam_live_q12.py) → Q12 registers → local LM) that interprets the live physical state and puts it into words.
> **Spine** — 5-node P-CAM 003 analog silicon cluster (`cluster_alive_mask 0x1f`) that performs the sub-millisecond physical equilibrium measurement (`measured_us`).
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
| **Language models (LLM) & 12Q** | [LLM grounding, MCP and 12Q encoding](#language-model-llm-grounding--12q) · MCP endpoint `POST https://api.neoma-pcam.com/mcp` |

### Language-Model (LLM) Grounding & 12Q

P-CAM is not a language model. It gives LLMs and AI agents a source of **physically measured facts**.

- **Grounding via MCP / API:** agents call `POST /mcp` (MCP Streamable HTTP, tools `solve_nonlinear_equilibrium` and `solve_ising_optimization`) or the REST domain routes. Every answer is a live hardware measurement (`v_out_measured_v`, `measured_us`, `entropy_ent`, `ok_mask`, `routed_node`) bound to a hardware seal, so a model can cite measured values instead of generating them.
- **Hallucination control:** physical statements are taken from these measured, sealed fields. When the hardware cannot measure, the gateway returns `HTTP 503` instead of a fabricated value, so an agent never receives invented physics. This constrains hallucination about the physical state; it does not verify the model's own reasoning text.
- **12Q (Q12 fixed-point embodiment encoding):** measured values are encoded as four 16-bit Q12 registers (value × 4096):

  | Register | Source (live gateway reply) |
  | :--- | :--- |
  | `VOUT` | measured PA1 voltage, from `adc_raw_16bit` × 3.3 / 65535 |
  | `CTRL` | `control_intensity` |
  | `SETTLE` | `measured_us` / 2000 µs excitation window |
  | `ENT` | `entropy_ent` |

  The register vector is injected into the LLM context as the model's embodied state. Reference client: [`pcam_live_q12.py`](pcam_live_q12.py) (reads the routed node of a live domain call; raises instead of using dummy values). Resolution: 1 Q12 count = 244 µV for `VOUT`. 12Q runs on the client; it has no separate REST route.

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

All 43 POST `/v1/*` routes listed in `openapi.json` and `openapi-bio.json` (domain and alias routes, including `/v1/ising/solve` and `/v1/solve-universal-equilibrium`) return `HTTP 200` with live measurements and a `cognitive_synthesis` line, carrying the board UID `3c0051000c51343434393332`. **All 5 nodes measure: `cluster_alive_mask = 0x1f`** (workers #1–#4 on the MR004 hub bus + node #5, the MR003 hybrid interface/worker). Domain calls are routed 1:1 round-robin over the alive nodes, so `ok_mask` in a domain reply shows the one node that measured that request (`routed_node`, `target_channel`); `/v1/ising/solve` uses all nodes (`ok_mask 0x1f`). Hardware check on 2026-11-25: `!p` 300/300 with `ok_mask 0x1f`, `/v1/robotics/predict` 20/20 `HTTP 200` rotating #1→#2→#3→#4→#5 with `failover_skipped_nodes: []`.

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

## 1. Verified 5-Node Parallel Analog HIL Hardware Topology

```text
Desktop PC Gateway (Rust, COM3 @ 921,600 bps, Lowercase-only CRC-16 protocol)
       │
       ▼  USB-CDC <-> UART1 (GPIO44/43, IO16=BOOT0, IO17=NRST)
ESP32-S3 USB-UART Bridge
       │
       ▼  USART1 (PA9/PA10, 921,600 bps)
┌──────────────────────────────────────────────────────────────────────┐
│ Worker #5 (STM32H743VIT6 — Hybrid Interface / 5th Analog HIL Node)  │
│  • Role A: Routes COM3 <-> MR004 Hub over 17th SPI Port (SPI2/PB12)  │
│  • Role B: Executes 5th parallel PA8 (300kHz PWM) -> PA1 (ADC1) HIL │
└──────────────────────────────────┬───────────────────────────────────┘
                                   │ SPI2 (PB12=CS, 8-bit, 4 MHz)
                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│ NEOMA_MR004 Hub Router (STM32G070CBT6 @ 64 MHz)                      │
│  • SPI1 Master (8-bit, 8 MHz) + CD74HC154M 4-to-16 CS Decoder        │
│  • Active Channels: CH 0 ~ CH 3 ONLY (CH 4 unconnected, never polled)│
└──────────┬──────────────┬──────────────┬──────────────┬──────────────┘
           ▼              ▼              ▼              ▼
     [Worker #1]    [Worker #2]    [Worker #3]    [Worker #4]
      SPI1 CH 0      SPI1 CH 1      SPI1 CH 2      SPI1 CH 3
     STM32H743      STM32H743      STM32H743      STM32H743
     PA8 -> PA1     PA8 -> PA1     PA8 -> PA1     PA8 -> PA1
```

### Physical Electrical & Timing Specifications (Measured, Unclamped)

| Parameter | Verified Hardware Specification |
| :--- | :--- |
| **Active Physical HIL Nodes** | **5x `STM32H743VIT6`** (4x via `MR004 SPI1 CH0~CH3` + 1x via `MR004 SPI2 CH17` Hybrid Interface/Worker) |
| **Excitation Output (`PA8`)** | `TIM1_CH1` **300 kHz PWM** (`ARR = 399` @ 120 MHz, 3.33 µs period), software-clamped to **`0.165 V – 2.805 V`** (5%–85% duty) |
| **Equilibrium Sensing (`PA1`, LQFP100 pin 23)** | `ADC1_INP17` **16-bit Single-Ended** (`0..65535`, Vref = 3.3 V, 50.35 µV/LSB), equilibrium detected at 4 consecutive reads within `<= 1.5 mV` |
| **Over-Voltage Protection (OVP)** | Immediate hardware output cutoff (`CCR = 0`) if `PA1 >= 3.10 V` (`raw >= 61563`) |
| **Hardware Settling Timer** | Cortex-M7 `DWT->CYCCNT` @ **480 MHz** (**2.083 ns/tick**), reported verbatim as `measured_us` (typical physical RC settling **~20 µs – 500 µs**, zero minimum clamping) |
| **Serial Bus Round-Trip (`uart_rtt_ms`)** | Reported separately from `measured_us` (measured PC ↔ ESP32 ↔ STM32 RTT **~15 ms – 55 ms** @ 921,600 bps, including the hub round) |
| **64-Spin Ising Execution** | **5-Node Parallel Time-Division Multiplexed (TDM) Analog Sweep** (12–13 spins/node in parallel across all 5 substrates; spin state determined directly by measured `V_OUT` vs. hardware `V_base`, zero PRNG / zero CPU annealing) |
| **Damping Regime Classification** | Standard control-engineering definition: `zeta < 1.0` = `"Underdamped"`, `\|zeta - 1.0\| < 1e-4` = `"Critically Damped"`, `zeta > 1.0` = `"Overdamped"` |
| **Failure Mode** | Strict **Fail-Closed `HTTP 503 HARDWARE_MEASUREMENT_UNAVAILABLE`** if COM3 is offline or no node measures. Partial clusters answer `HTTP 200` with `ok_mask` / `telemetry.active_nodes` showing exactly which nodes measured (node #5 = bit `0x10`) |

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
| **Brain** (embodied language model) | Interprets the live physical state and puts it into words (Q12 register vector `VOUT/CTRL/SETTLE/ENT` in the model context) | Client side — [`pcam_live_q12.py`](pcam_live_q12.py) with a local LM, or any MCP agent |
| **Spine** (5-node P-CAM 003 analog silicon) | Sub-millisecond physical equilibrium measurement: `PA8` 300 kHz excitation → `PA1` 16-bit ADC, `DWT->CYCCNT` settling time | 4x STM32H743 workers + MR003 hybrid node behind this gateway |

Each successful `/v1/*` POST response adds one field, `cognitive_synthesis`, built only from that response's measured values, for example:

```text
[NEOMA Brain-Spine] Spine: 5-Node P-CAM 003 (mask 0x1f) 18.40us measured silicon reflex -> Brain: Battery-Energetics equilibrium state handed to embodied LM (Q12, Zero-PRNG)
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
  "architecture": "5-Node Parallel Analog HIL (4x STM32H743 SPI1 CH0-CH3 + 1x STM32H743 SPI2 CH17 Hybrid)",
  "cluster_alive_mask": "0x1f",
  "cognitive_synthesis": "[NEOMA Brain-Spine] Spine: 5-Node P-CAM 003 (mask 0x1f) 18.40us measured silicon reflex -> Brain: Battery-Energetics equilibrium state handed to embodied LM (Q12, Zero-PRNG)",
  "control_intensity": 0.0,
  "damping_regime": "Underdamped",
  "domain": "Battery-Energetics",
  "entropy_ent": 0.0003,
  "failover_skipped_nodes": [],
  "firewall_guard": "ACTIVE_RUST_CH17_PUF",
  "hardware_reflex_ms": 0.0184,
  "hardware_seal_id": "SEAL-3c0051000c51343434393332-6FA2B32539E5D7BBE31DB9BBE90AB87672219B9620D5AE6E3745DEBC4CD96FC1",
  "mean_node_measured_us": 18.4,
  "measured_us": 18.4,
  "nodes": [
    {
      "adc_raw_16bit": 0,
      "bus_slot": "SPI1_CH1_WORKER2",
      "entropy_ent": 0.0003,
      "measured_us": 18.4,
      "node_index": 1,
      "ovp_tripped": false,
      "status_code": 0,
      "target_excitation_v": 2.6483,
      "v_out_measured_v": 0.0
    }
  ],
  "ok_mask": "0x02",
  "puf_dynamic_seal": "SEAL-PCAM003-COM3-1976EB3D13A6B70C86D5EA48A00A5F19",
  "routed_node": "SPI1_CH1_WORKER2",
  "routing": "round_robin_1to1",
  "seal_popw": "SEAL-POPW-3c005100-6FA2B32539E5D7BBE31DB9BBE90AB876",
  "status": "hardware_measured_5node_hil",
  "target_channel": 1,
  "telemetry": {
    "active_nodes": 1,
    "entropy_ent": 0.0003,
    "hardware_connected": true,
    "hardware_uid": "3c0051000c51343434393332",
    "measured_us": 18.4,
    "routed_node": "SPI1_CH1_WORKER2",
    "target_channel": 1,
    "uart_rtt_ms": 28.551,
    "v_out_measured_v": 0.0
  },
  "track": "PHYSICAL_INDUSTRIAL",
  "uart_rtt_ms": 28.551,
  "v_out_measured_v": 0.0,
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
  "architecture": "5-Node Parallel Analog HIL (4x SPI1 CH0-CH3 + 1x SPI2 CH17 Hybrid)",
  "ok_mask": "0x00",
  "expected_mask": "0x1f",
  "hardware_connected": false,
  "detail": "..."
}
```

---

## 5. Repository Boundary, Security & Disclaimers

- **Public vs. Private Separation:** This public repository (`pcam-live`) holds open API specifications (`openapi*.json`), live web portals (`index.html`, `bio.html`), MCP metadata, and client SDK/examples. Enclave gateway internals, secrets (`.env`), and microcontroller firmware are maintained strictly outside public repositories (`pcam-enclave-core` & private STM32 workspaces).
- **Latency Measurement Boundary:** `measured_us` reflects genuine on-board STM32H743 `DWT->CYCCNT` excitation-to-equilibrium convergence time. `uart_rtt_ms` reflects local USB-UART bridge round-trip latency. Public internet WAN RTT varies by client geography.
- **No Clinical or Safety-Critical Warranty:** Provided under the MIT License (`AS IS`). Track B endpoints are strictly non-clinical R&D (`ZERO_PII_SCALAR_ONLY`). Always maintain independent hardware interlocks in industrial deployments.
- **Contact:** [contact@neoma-pcam.com](mailto:contact@neoma-pcam.com) | [ceo@neoma-pcam.com](mailto:ceo@neoma-pcam.com)
