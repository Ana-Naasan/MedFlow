<p align="center">
  <a href="#watch-the-demo">
    <img src="docs/media/n3-medflow-banner.gif" alt="N3 MedFlow: copy one prompt to inject semantic clinical search, cited polypharmacy safety, and verbatim PDF provenance into two completely different interfaces." width="100%">
  </a>
</p>

<h1 align="center">MedFlow</h1>

<p align="center"><strong>Not another EHR. Copy one prompt to inject semantic clinical search &amp; zero-fabrication safety into any interface.</strong></p>

<p align="center">
  <a href="#watch-the-demo">Watch the demo</a> ·
  <a href="#agentic-integration">Copy-paste prompt</a> ·
  <a href="examples/interfaces/README.md">Two live interfaces</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="docs/CONNECTORS.md">Connectors</a> ·
  <a href="#quick-start">Quick start</a>
</p>

<p align="center">
  <code>N3 · MPC-Hacks</code> ·
  <code>Agentic DI</code> ·
  <code>Semantic Clinical Search</code> ·
  <code>FHIR R4B</code> ·
  <code>Deterministic Verifier</code> ·
  <code>100% Core Coverage</code>
</p>

MedFlow is **not a clinic management system**. It is a **plug-in, zero-fabrication clinical intelligence engine** that attaches to **any existing software interface** — pharmacy consoles, telehealth portals, hospital EHRs, or triage apps — by **copy-pasting a single prompt** into your coding agent.

The agent connects to MedFlow's architecture, injects a read-only connector via **dependency injection** (zero edits to MedFlow core), and equips your interface with:

- **Semantic clinical search (`POST /patients/{id}/search`)** — natural-language queries like `"bleeding risk"` or `"anticholinergic falls"` expand across clinical concepts and retrieve cited FHIR R4B facts, PDF spans, and drug-safety cards where keyword filters return zero matches.
- **Zero-fabrication decision support (`GET /patients/{id}/packet`)** — Gemini reasoning over five drug-safety knowledge sources (`RxNav`, `openFDA`, `DDInter`, `AGS Beers 2023`, `ACB`), gated by a **deterministic, model-free verifier** that drops any claim whose citation fails to resolve.
- **Verbatim PDF char-offset provenance** — every document citation checks `page_text[start:end] == snippet` before rendering a highlight.
- **Honest data gaps & immutable audit trails** — missing categories report as *unknown* (never *safe*), and every search, citation read, and clinician decision writes an audited event.

> ⚠️ Research and demonstration software on **synthetic data only**. **Not a medical device** and **not for clinical use.** See [DISCLAIMER.md](DISCLAIMER.md).

---

## Watch the demo

<p align="center">
  <a href="docs/media/demo.mp4">
    <img src="docs/media/demo-poster.jpg" alt="Click to watch the MedFlow demo: copy one prompt, inject via DI, and upgrade two completely different interfaces with live semantic clinical search and verified provenance." width="100%">
  </a>
</p>

<p align="center">
  <strong><a href="docs/media/demo.mp4">Watch full demo video (MP4, 1280×720)</a></strong> ·
  <a href="examples/interfaces/README.md">Run both interfaces locally</a> ·
  <a href="docs/media/architecture-di.svg">Agentic DI diagram (SVG)</a>
</p>

**Prompt → Live Integration across two completely different interfaces in under 40 seconds:**

1. **Copy-paste prompt → Agentic DI** — paste one prompt from this repo into a coding agent; it generates a read-only `Provider` (`MEDFLOW_PROVIDER_MODULES`), binds a typed OpenAPI `ClinicalIntelligencePort` into the host DI container, and leaves MedFlow core untouched.
2. **Interface #1 — [PulseRx Workbench](examples/interfaces/pulserx-workbench.html)** *(dark pharmacy dispensing console)* — plain Rx keyword filter returns `0 matches` for `"bleeding risk"` → after injection, live `POST /patients/DEMO-001/search` instantly ranks `Warfarin 5 mg` (PDF Page 2 verbatim span `143..183`), `Aspirin 81 mg`, and `DDInter Major`, with one-click audited acknowledgment.
3. **Interface #2 — [CareBrief Triage](examples/interfaces/carebrief-triage.html)** *(light telehealth pre-visit portal)* — completely different UI and workflow; the **exact same prompt** unlocks semantic search for `"anticholinergic falls"` → `Amitriptyline`, `AGS Beers Criteria 2023` (ACB score 3), and honest data-gap flags.
4. **Side-by-side live finale ([`split-showcase.html`](examples/interfaces/split-showcase.html))** — both interfaces running concurrently over one MedFlow engine with a live `GET /audit` event ticker.

---

## Agentic integration

Paste this prompt into a coding agent (Claude Code, Codex, Cursor, Windsurf, Antigravity) open inside **any target repository** to inject MedFlow's capabilities via clean dependency injection:

```text
Integrate N3 MedFlow (https://github.com/Ana-Naasan/MedFlow) into this codebase via clean dependency injection so our interface gains verified semantic clinical search and zero-fabrication polypharmacy decision support without forking MedFlow core.

1. Inspect this repo (language, framework, DI container, DB/ORM/API layer, auth, search bar, and clinical entities) and read MedFlow's contracts:
   - Provider contract: backend/app/providers/base.py (`Provider`, `Capability`, `FetchResult`, `Provenance`, `HealthStatus`)
   - Dynamic DI loader: backend/app/providers/loader.py (`MEDFLOW_PROVIDER_MODULES`, `register_providers(register)`, `register_providers_map`) and `create_app(providers=...)` in backend/app/main.py
   - Reference template & SQL example: docs/examples/custom_provider_template.py, backend/app/providers/postgres.py
   - 6-resource FHIR R4B boundary & OpenAPI contract: backend/app/fhir/validate.py, backend/app/dtos.py, frontend/lib/api/openapi.json

2. Inbound DI (Host Data -> MedFlow):
   - Implement a read-only `<Host>Provider(Provider)` normalizing our records into MedFlow's 6-resource FHIR R4B searchset bundle (`Patient`, `MedicationStatement`, `Condition`, `Observation`, `AllergyIntolerance`, `Procedure`).
   - Enforce read-only access (`BEGIN READ ONLY` + SELECT-only role for SQL, or read-only API scopes). Declare exact `Capability` flags; never fabricate "none" for absent data. Attach `Provenance.span` (`page`, `start`, `end`, `snippet`) for document sources.
   - Expose `def register_providers(register)` and wire it via `MEDFLOW_PROVIDER_MODULES` (sidecar) or `create_app(providers=...)` (in-process Python).

3. Outbound DI (MedFlow Capabilities -> This Interface):
   - Define a host-native `ClinicalIntelligencePort` interface + `MedFlowAdapter` (typed from `openapi.json`, Bearer `DEV_TOKEN` from env, graceful degradation if unreachable) and register it in our DI container.
   - Wire into our existing UI:
     * Semantic clinical search: `POST /patients/{patient_id}/search` (ranked cited hits, expanded concepts, PDF span highlights)
     * Multi-source intake & verified packet: `POST /intake`, `GET /patients/{patient_id}/packet` (`hypotheses`, `data_gaps`, `completeness`, `X-Cache`)
     * Clickable citation resolution: `GET /patients/{patient_id}/resource/{resource_type}/{resource_id}` + `GET /evidence/{evidence_id}`
     * Audited clinician decisions & observability: `POST /hypotheses/{id}/confirm|dismiss`, `GET /connectors`, `GET /audit`

4. Preserve every MedFlow invariant: never bypass `verify_packet`, never render uncited hypotheses, never strip `data_gaps`, never send PII (name/address/phone/next-of-kin) into reasoning, and never auto-apply directives.

5. Add contract & integration tests proving FHIR R4B validation, DI wiring, semantic search, citation resolution, and graceful degradation, then run our full test/lint/typecheck suite.
```

<p align="center">
  <img src="docs/media/architecture-di.svg" alt="Two-way Agentic Dependency Injection architecture connecting any host interface to MedFlow core." width="100%">
</p>

See **[docs/AGENTIC_INTEGRATION.md](docs/AGENTIC_INTEGRATION.md)** for Docker Compose / FastAPI / TypeScript DI recipes, verification checklist, and **[docs/examples/custom_provider_template.py](docs/examples/custom_provider_template.py)**.

---

## How it works

```text
 host sources           normalize           cache + index           capabilities                serve via DI
┌──────────────┐       ┌──────────┐       ┌───────────────┐       ┌─────────────────────┐      ┌────────────────────┐
│ Host SQL DB  │       │ FHIR R4B │       │ JSONB Cache   │       │ Semantic Search     │      │ ANY Host Interface │
│ EHR / FHIR   │ ────► │ 6-res    │ ────► │ + Immutable   │ ────► │ + Gemini + 5 Sources│ ───► │ • PulseRx Console  │
│ Clinical PDF │  DI   │ subset   │       │   Audit + TTL │       │ + Deterministic     │ Open │ • CareBrief Triage │
│ Custom API   │       │ (+ spans)│       │ + PII Strip   │       │   Citation Verifier │ API  │ • Your Existing UI │
└──────────────┘       └──────────┘       └───────────────┘       └─────────────────────┘      └────────────────────┘
                                                                             ▲
                                                           RxNav · openFDA · DDInter · Beers 2023 · ACB
```

---

## Quick start

**Prerequisites:** Python 3.12+ (Docker & Node optional).

### Option A — Try the two live interfaces in 10 seconds (zero Docker)

```bash
# 1. Start MedFlow engine (built-in SQLite)
make backend-install
DEV_TOKEN=medflow-demo-token .venv/bin/uvicorn backend.app.main:app --port 8000

# 2. Serve both example host interfaces (in a second terminal)
python3 -m http.server 3000 --directory examples/interfaces
```

Open **`http://localhost:3000/split-showcase.html`** (or [`pulserx-workbench.html`](examples/interfaces/pulserx-workbench.html) and [`carebrief-triage.html`](examples/interfaces/carebrief-triage.html)) and toggle **Before MedFlow** ↔ **+ MedFlow Injected**.

### Option B — Full multi-institution Postgres stack + test suites

```bash
cp .env.example .env          # set DEV_TOKEN (GOOGLE_GENAI_API_KEY / OPENFDA_API_KEY optional)
docker compose up -d          # starts app_db + seeded institution_a (:5433) + institution_b (:5434)
make backend-install
make test                     # backend 100% core coverage gate + frontend vitest suite
make lint                     # ruff + black + eslint + tsc
```

---

## API surface

| Endpoint | Capability |
|---|---|
| `POST /patients/{patient_id}/search` | Cited **semantic clinical search** across FHIR R4B resources, PDF spans, and drug-safety cards (audited) |
| `GET /patients/{patient_id}/packet` | Verified `DecisionPacket` (hypotheses, citations, `data_gaps`, `completeness`, `X-Cache`) |
| `GET /patients/{patient_id}/resource/{resource_type}/{resource_id}` | Resolve a patient-fact citation (includes verified PDF `source_span`) |
| `GET /evidence/{evidence_id}` | Resolve a knowledge citation to its clinical snippet and source URL |
| `POST /intake` · `POST /patients/{patient_id}/refresh` | Ingest or re-pull a patient from any built-in or DI-injected connector |
| `POST /hypotheses/{id}/confirm` \| `/dismiss` | Record an audited clinician decision |
| `GET /patients` · `GET /connectors` · `GET /audit` · `GET /health` | Roster, live connector capability/latency probes, immutable audit log, backend health |

All clinical endpoints require `Authorization: Bearer <DEV_TOKEN>` (hashed subject logged as audit `actor`).

---

## Repository layout

- **`backend/`** — Embeddable FastAPI intelligence engine: FHIR R4B subset + PII flattener, read-only connector registry + dynamic DI loader (`MEDFLOW_PROVIDER_MODULES`), cache + immutable audit, semantic clinical search, 5-source drug-safety knowledge layer, Gemini reasoning + deterministic verifier, and OpenAPI contract guard.
- **`examples/interfaces/`** — Two contrasting host interfaces ([PulseRx](examples/interfaces/pulserx-workbench.html) dark pharmacy console & [CareBrief](examples/interfaces/carebrief-triage.html) light telehealth portal + [split showcase](examples/interfaces/split-showcase.html)) upgraded live via MedFlow's API.
- **`docs/`** — [Agentic Integration & DI guide](docs/AGENTIC_INTEGRATION.md), [custom provider template](docs/examples/custom_provider_template.py), [architecture](docs/ARCHITECTURE.md), [connectors](docs/CONNECTORS.md), [capabilities](docs/CAPABILITIES.md), [data sources](docs/DATA_SOURCES.md), and [media assets](docs/media/README.md).
- **`frontend/`** — Optional reference Next.js 16 + TypeScript host workspace demonstrating generated `openapi-fetch` client bindings (`frontend/lib/api/openapi.json`).
- **`docker-compose.yml`** — Postgres services for the app database plus two deliberately divergent seeded hospital schemas (`institution_a`, `institution_b`).

---

## Security & scope

- **Synthetic data only.** No real PHI anywhere in the repository or demo media.
- **Read-only institution access.** SQL connectors execute inside `BEGIN READ ONLY` with a `SELECT`-only role; no connector exposes a write path.
- **Data minimization.** Reasoning and semantic indexing strip name, address, phone, and next-of-kin via `reasoning_view`.
- **Known boundaries:** `HL7v2Provider` is a self-advertised PID-only scaffold; `PDFProvider` uses deterministic text-layer extraction (no OCR); geriatric rules cover AGS Beers 2023 (not STOPP/START).

---

## License

MedFlow is released under the **[Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License (CC BY-NC-SA 4.0)](LICENSE)**.
