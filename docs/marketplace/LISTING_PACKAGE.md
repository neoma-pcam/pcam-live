# NEOMA P-CAM — Cloud Marketplace Listing Package (AWS · Azure · Google Cloud)

Copy-ready text for the three seller consoles, plus the technical values they ask for.
All figures are live measurements of v7.0.0 (3-node cluster, `cluster_alive_mask 0x13`), taken from
[`benchmarks/nasa_b0005_v7_3node_run.csv`](../../benchmarks/nasa_b0005_v7_3node_run.csv) (168 calls, 2026-12-14 UTC) and the
2026-12-15 MCP checks. Nothing here claims more than those runs show.

Prepared 2026-12-15. Final: seller DolOveneed; one price on all three marketplaces, USD 0.02 per hardware measurement (dimension `measurements`).

**Status (2026-12-15):** AWS Marketplace — **Public** ([listing](https://aws.amazon.com/marketplace/pp?sku=1jf9a5uzkidll54e6e0650xaf), Product ID `prod-3co2hw6gj4e6c`, product code `1jf9a5uzkidll54e6e0650xaf`); fulfillment and `BatchMeterUsage` verified with a live subscription. Microsoft Azure — next. Google Cloud — after Azure.

---

## 0. Technical values for the consoles

| Field | Value |
| :--- | :--- |
| Seller / publisher (legal entity) | DolOveneed — use exactly this name on all three seller accounts |
| Product website | https://neoma-pcam.github.io/pcam-live/ |
| API base URL | https://api.neoma-pcam.com |
| API reference | https://api.neoma-pcam.com/docs (OpenAPI: https://api.neoma-pcam.com/openapi.json) |
| MCP endpoint | https://api.neoma-pcam.com/mcp (discovery: https://api.neoma-pcam.com/.well-known/mcp.json) |
| Health | https://api.neoma-pcam.com/health |
| Privacy policy | https://api.neoma-pcam.com/privacy (mirror: https://neoma-pcam.github.io/pcam-live/privacy.html) |
| Terms of use / EULA | https://api.neoma-pcam.com/terms (mirror: https://neoma-pcam.github.io/pcam-live/terms.html) |
| Support / SLA | https://api.neoma-pcam.com/support (mirror: https://neoma-pcam.github.io/pcam-live/support.html) |
| Support e-mail | support@neoma-pcam.com |
| **AWS** public listing | https://aws.amazon.com/marketplace/pp?sku=1jf9a5uzkidll54e6e0650xaf (Product ID `prod-3co2hw6gj4e6c`) |
| **AWS** fulfillment URL | `https://api.neoma-pcam.com/aws-marketplace/register` |
| **AWS** EventBridge target | `https://api.neoma-pcam.com/aws-marketplace/events` (API destination, header `x-aws-eb-secret`) |
| **Azure** landing page URL | `https://api.neoma-pcam.com/azure-marketplace/landing` |
| **Azure** connection webhook | `https://api.neoma-pcam.com/azure-marketplace/webhook` |
| **Azure** Entra redirect URI (app registration) | `https://api.neoma-pcam.com/azure-marketplace/landing/callback` |
| **Google** sign-up URL | `https://api.neoma-pcam.com/gcp-marketplace/signup` |
| **Google** Pub/Sub push endpoint | `https://api.neoma-pcam.com/gcp-marketplace/pubsub?token=<GCP_PUBSUB_PUSH_TOKEN>` |
| Billing unit (all three) | 1 successful hardware measurement (HTTP 2xx); failed calls (503 / 401 / 429) are never counted |

---

## 1. Names and short texts

- **Product name (≤ 50 chars, fits Azure):** `NEOMA P-CAM Analog Hardware Measurement API`
- **Alternative (≤ 50):** `NEOMA P-CAM — Live Analog HIL Measurements for AI`
- **Search summary / tagline (≤ 100 chars):**
  `Live analog hardware measurements for AI agents and apps over REST and MCP — signed, fail-closed.`
- **Short description (≤ 256 chars):**
  `NEOMA P-CAM gives software and AI agents measured values from a live analog hardware-in-the-loop cluster. Each call drives a real node and returns what it measured, with a signature. If nothing can be measured, the API returns HTTP 503 — never a guess.`

## 2. Highlights (3 bullets, each ≤ 250 chars)

1. **Measured, not generated.** Each call excites one node of a live analog cluster and returns its on-chip settling time (median 538 µs), output voltage and node state, signed with Ed25519 so you can verify it later.
2. **Fail-closed by design.** When the hardware cannot produce a valid reading, the API returns HTTP 503 instead of a value, and the call is not billed. Your agents never receive a fabricated number.
3. **Ready for AI agents.** Standard MCP (Streamable HTTP) plus an OpenAPI 3.1 spec work with Claude, the OpenAI Agents SDK, Cursor, LangChain and function-calling tools; every result includes a rule-based diagnosis.

## 3. Long description (≈ 2,000 chars, plain text — Azure accepts basic HTML)

```
NEOMA P-CAM is an API that returns physical measurements instead of model output.

Behind the API runs a hardware-in-the-loop cluster of analog nodes (currently 3 active nodes on a 5-slot bus). Each request is mapped to a bounded excitation (0.165–2.805 V) on one node, chosen by a 1:1 round-robin router with failover. The node settles, a 16-bit converter measures the result, and the response returns:
- measured_us: on-chip settling time from the microcontroller cycle counter (median 538 µs in a 168-call run on 14 Dec 2026; 2,000 µs means the node did not settle within the window),
- v_out_measured_v and the raw 16-bit reading,
- cluster_alive_mask (0x13 = all active nodes healthy) and the node that answered,
- derived values (damping ratio zeta, damping regime) and a rule-based diagnosis with next steps,
- an HMAC seal and an Ed25519 signature you can verify with the public key from /v1/telemetry.

If no valid measurement can be taken, the API returns HTTP 503 HARDWARE_MEASUREMENT_UNAVAILABLE. It never substitutes a simulated value, and failed calls are not billed.

Interfaces
- REST: 40 routes (17 industrial / physical domains and 23 non-clinical life-science domains) and an Ising solver for up to 64 spins (about 10 ms of hardware time per call).
- MCP (Streamable HTTP) at /mcp with tools solve_nonlinear_equilibrium and solve_ising_optimization, and a diagnosis prompt.
- OpenAPI 3.1 at /openapi.json for function calling.

Performance (live, 168 sequential calls from the public internet): 100% HTTP 200, round trip median 152 ms, p95 164 ms.

What it is not: P-CAM is not a language model and does not provide validated predictions for your equipment. Domain outputs are mappings of the measurement; in our NASA B0005 battery run the outputs showed no meaningful correlation with state of health (|r| < 0.07). Use P-CAM as a source of signed physical measurements and hardware-timed signals, not as a replacement for your own models or safety systems. The service runs at a single site in Korea; see the support page for service levels.
```

## 4. Architecture

```mermaid
flowchart LR
    C[Client app / AI agent] -- HTTPS REST or MCP, API key --> CF[Cloudflare edge + tunnel]
    CF --> GW[NEOMA gateway v7.0.0<br/>auth · rate limit · fail-closed · seals · metering]
    GW -- serial link --> R[Hardware router]
    R --> N1[Analog node 1]
    R --> N2[Analog node 2]
    R --> N5[Analog node 5]
    GW -. subscription + usage .-> MP[AWS / Azure / Google Cloud Marketplace]
```

Text version (for forms without images):

```
Client / AI agent
   │  HTTPS (REST or MCP Streamable HTTP), API key per subscriber
   ▼
Cloudflare edge (TLS) ──tunnel──► NEOMA gateway (Rust, v7.0.0, Korea)
                                    • API key check, 30 req/s per IP
                                    • fail-closed: 503 if no valid measurement
                                    • HMAC seal + Ed25519 signature
                                    • marketplace fulfillment, events, hourly usage reporting
                                    │ serial link
                                    ▼
                                  Hardware router (1:1 round robin + failover)
                                    ├─ analog node 1
                                    ├─ analog node 2
                                    └─ analog node 5      (cluster_alive_mask 0x13)
```

Data handling: request bodies are processed in memory and not stored; only subscriber records and usage counts are kept (see the privacy policy).

## 5. Pricing (final)

One usage dimension, one price, on all three marketplaces:

| Dimension ID | Display name | Description (for the console) | Unit | Price |
| :--- | :--- | :--- | :--- | :--- |
| `measurements` | Hardware measurement | One successful hardware measurement (REST call or MCP tool call). Calls that return an error, including HTTP 503 when no measurement was taken, are not billed. | 1 successful call | **USD 0.02** |

- Every route (domains, Ising, MCP tools) is billed at this one unit. No free trial, no second dimension.
- Per marketplace:
  - **AWS:** SaaS usage-based pricing, dimension `measurements`, USD 0.02 per unit.
  - **Azure:** SaaS plan with monthly flat rate USD 0 and metered dimension `measurements` at USD 0.02 per unit (no included quantity). If Partner Center does not accept a USD 0 base fee, stop and decide before changing the price.
  - **Google Cloud:** usage-based plan, metric `measurements`, USD 0.02 per unit.
- Server: set `AWS_METERING_DIMENSION=measurements` and `AZURE_METERING_DIMENSION=measurements`; for Google set `GCP_METRIC_NAME` to the metric name Producer Portal generates for `measurements`.
- Enterprise private offers (commitment, higher rate limit) use the same dimension.

---

## 6. Server configuration (owner sets these in `pcam-gateway/.env`, then restarts the gateway task)

| Variable | Marketplace | Purpose |
| :--- | :--- | :--- |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (or an `AWS_PROFILE`) | AWS | Credentials of an IAM user/role in the **seller** account with `aws-marketplace:ResolveCustomer`, `aws-marketplace:BatchMeterUsage` |
| `AWS_EVENTBRIDGE_SECRET` | AWS | Random string; the same value goes into the EventBridge connection header `x-aws-eb-secret` |
| `AWS_METERING_DIMENSION` | AWS | `measurements` (enables hourly BatchMeterUsage) |
| `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` | Azure | Microsoft Entra app registration used for the SaaS Fulfillment API and buyer sign-in |
| `AZURE_METERING_DIMENSION` | Azure | `measurements` (enables hourly batchUsageEvent) |
| `GCP_PROVIDER_ID` | Google | Your provider ID from Producer Portal |
| `GCP_SERVICE_ACCOUNT_KEY_PATH` | Google | Path to the JSON key of the service account that has Procurement + Service Control access |
| `GCP_PUBSUB_PUSH_TOKEN` | Google | Random string; put it in the push endpoint URL `?token=` |
| `GCP_SERVICE_NAME`, `GCP_METRIC_NAME` | Google | From Producer Portal → Technical integration (service name, e.g. `neoma-pcam.endpoints.<project>.cloud.goog`, and the metric of the `measurements` plan dimension) |
| `GCP_SIGNUP_AUDIENCE` | Google | Optional, default `api.neoma-pcam.com` |

Check: `curl http://127.0.0.1:8000/marketplace/status` on the gateway machine shows which integrations are configured (no secret values).

## 7. Console steps (owner)

### AWS Marketplace (Management Portal → Products → SaaS)
1. **IAM (seller account):** create a role/user with `AWSMarketplaceMeteringFullAccess` (ResolveCustomer + BatchMeterUsage) and put its credentials in `.env` (section 6).
2. **Product → Edit product information:** paste sections 1–3; upload logo; links = privacy / terms / support URLs above.
3. **Pricing:** Usage-based, dimension `measurements`, USD 0.02 (section 5).
4. **Technical integration → Fulfillment URL:** `https://api.neoma-pcam.com/aws-marketplace/register`.
5. **EventBridge (us-east-1):** create an API destination `https://api.neoma-pcam.com/aws-marketplace/events` with connection auth "API key", header `x-aws-eb-secret` = your `AWS_EVENTBRIDGE_SECRET`; create a rule with event pattern `{"source": ["aws.agreement-marketplace"]}` targeting it.
6. Submit the limited listing → AWS runs the integration test (subscribe → landing page shows key → metering record) → request public visibility.

### Microsoft Partner Center (Marketplace offers → New offer → Software as a Service)
1. **Entra ID → App registrations → New:** multi-tenant, redirect URI (Web) `https://api.neoma-pcam.com/azure-marketplace/landing/callback`, enable **ID tokens**; create a client secret. Put tenant ID, client ID, secret in `.env`.
2. **Offer setup:** "Yes, I would like to sell through Microsoft" (transactable).
3. **Properties / Offer listing:** paste name (section 1), search summary, short + long description, links.
4. **Technical configuration:** Landing page URL `https://api.neoma-pcam.com/azure-marketplace/landing`, Connection webhook `https://api.neoma-pcam.com/azure-marketplace/webhook`, Microsoft Entra tenant ID and app ID = the app from step 1.
5. **Plan overview → New plan:** flat rate USD 0 / month + metered dimension `measurements` at USD 0.02 (section 5).
6. **Review and publish** → preview audience test (buy the plan with a test tenant, confirm the key page and a webhook) → **Go live**.

### Google Cloud Producer Portal (SaaS)
1. **Project:** create/choose the provider project; your Partner Engineer enables the Partner Procurement API; create a service account with Procurement and Service Control roles; download its JSON key to the gateway machine; set `GCP_PROVIDER_ID`, `GCP_SERVICE_ACCOUNT_KEY_PATH`.
2. **Pub/Sub:** Google creates the topic `projects/cloudcommerceproc-prod/topics/<provider>`; create a **push** subscription to `https://api.neoma-pcam.com/gcp-marketplace/pubsub?token=<GCP_PUBSUB_PUSH_TOKEN>`.
3. **Product details:** paste sections 1–3, links, logo.
4. **Pricing:** usage-based metric for `measurements` at USD 0.02; copy the generated service name / metric name into `GCP_SERVICE_NAME` / `GCP_METRIC_NAME`.
5. **Technical integration:** Sign-up URL `https://api.neoma-pcam.com/gcp-marketplace/signup`, SSO off (the sign-up page issues the key).
6. Submit for review → Google runs the integration test → publish.

> Google Workspace Marketplace is for apps that run inside Gmail/Docs/Drive with Google sign-in; an HTTP measurement API belongs on **Google Cloud Marketplace** (SaaS). Workspace would need a separate Workspace add-on and is not prepared here.
