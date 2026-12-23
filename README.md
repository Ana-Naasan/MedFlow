<p align="center">
  <a href="#watch-the-demo">
    <img src="docs/media/n3-medflow-banner.gif" alt="N3 MedFlow live demo preview showing multi-source FHIR R4B intake, cited DecisionPacket cards, PDF char-offset highlight verification, knowledge cards, live connector health, and agentic dependency injection." width="100%">
  </a>
</p>

<h1 align="center">MedFlow</h1>

<p align="center"><strong>Polypharmacy decision support that never fabricates.</strong></p>

<p align="center">
  <a href="#watch-the-demo">Watch the demo</a> ·
  <a href="#agentic-integration">Agentic Integration</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="docs/CONNECTORS.md">Connectors</a> ·
  <a href="docs/CAPABILITIES.md">Capabilities</a> ·
  <a href="#quick-start">Quick start</a>
</p>

<p align="center">
  <code>N3 · MPC-Hacks</code> ·
  <code>FHIR R4B</code> ·
  <code>FastAPI + Python 3.12</code> ·
  <code>Next.js 16 + TypeScript</code> ·
  <code>Gemini + Deterministic Verifier</code>
</p>

MedFlow ingests a patient's record from heterogeneous clinical sources (divergent hospital SQL schemas, FHIR servers, clinical PDFs, HL7v2 messages), normalizes everything into a unified **6-resource FHIR R4B subset**, reasons with Gemini over **five drug-safety knowledge sources**, and gates every claim through a **deterministic, model-free verifier** so only resolvable, cited findings reach the clinician.

> **Core guarantee:** every clinical claim surfaced carries a **resolvable citation** to a real cached source or evidence card. The verifier drops any hypothesis whose citations fail to resolve — including verbatim PDF char-offset checks (`page_text[start:end] == snippet`). If nothing survives, the packet abstains. The system gathers and connects evidence; the clinician decides.

> ⚠️ Research and demonstration software on **synthetic data only**. **Not a medical device** and **not for clinical use.** See [DISCLAIMER.md](DISCLAIMER.md).

---

## Watch the demo

<p align="center">
  <a href="docs/media/demo.mp4">
    <img src="docs/media/demo-poster.jpg" alt="Click to watch the full MedFlow demo video showing cited decision packets and PDF char-offset highlight verification." width="100%">
  </a>
</p>

<p align="center">
  <strong><a href="docs/media/demo.mp4">Watch full demo video (MP4, 1280×720)</a></strong> ·
  <a href="docs/media/n3-medflow-banner.svg">Static banner (SVG)</a> ·
  <a href="docs/media/architecture-di.svg">Agentic DI diagram (SVG)</a>
</p>

The walkthrough captures the live FastAPI backend and Next.js clinician UI end to end:

1. **Clinician workspace & connector intake** — sign in with an audited clinician identity and ingest a clinical PDF discharge summary (`POST /intake`) into MedFlow's 6-resource FHIR R4B cache.
2. **Cited `DecisionPacket` review** — inspect tiered polypharmacy hypotheses (`Warfarin + Aspirin` major bleeding risk, `Amitriptyline` AGS Beers 2023 anticholinergic burden) alongside honest `completeness` and `data_gaps` banners.
3. **Verifiable PDF char-offset highlights & knowledge cards** — click any citation chip to open the source drawer showing exact PDF page/character spans (`page_text[start:end] == snippet`) or resolved DDInter / AGS Beers 2023 / openFDA evidence cards.
4. **Clinician decision & immutable audit trail** — acknowledge a hypothesis and inspect live connector probes (`GET /connectors`), backend health (`GET /health`), and every logged read/decision (`GET /audit`).

---

## Agentic integration

Connect MedFlow to **any existing software** (EHR, pharmacy tool, clinic portal, or hospital backend in any language) by pasting one prompt into your coding agent (Claude Code, Codex, Cursor, Windsurf, Antigravity).

The agent inspects your host repository, generates a **read-only `Provider` adapter** injected via `MEDFLOW_PROVIDER_MODULES` or `create_app(providers=...)` (zero edits to MedFlow core), and binds a typed `ClinicalDecisionSupportPort` into your software's native dependency-injection container.

<p align="center">
  <img src="docs/media/architecture-di.svg" alt="Two-way Agentic Dependency Injection architecture connecting any host software to MedFlow core." width="100%">
</p>

### Copy-paste prompt

Click the copy icon on the block below and paste it directly into a coding agent open in your target repository:

```text
Integrate N3 MedFlow (https://github.com/Ana-Naasan/MedFlow) into this codebase via clean dependency injection so our software gains verified, zero-fabrication polypharmacy decision support without forking MedFlow core.

1. Inspect this repo (language, framework, DI container, DB/ORM/API layer, auth, and clinical entities) and read MedFlow's contracts:
   - Provider contract: backend/app/providers/base.py (`Provider`, `Capability`, `FetchResult`, `Provenance`, `HealthStatus`)
   - Dynamic DI loader: backend/app/providers/loader.py (`MEDFLOW_PROVIDER_MODULES`, `register_providers(register)`, `register_providers_map`) and `create_app(providers=...)` in backend/app/main.py
   - Reference template & SQL example: docs/examples/custom_provider_template.py, backend/app/providers/postgres.py
   - 6-resource FHIR R4B boundary & OpenAPI contract: backend/app/fhir/validate.py, backend/app/dtos.py, frontend/lib/api/openapi.json

2. Inbound DI (Host Data -> MedFlow):
   - Implement a read-only `<Host>Provider(Provider)` normalizing our records into MedFlow's 6-resource FHIR R4B searchset bundle (`Patient`, `MedicationStatement`, `Condition`, `Observation`, `AllergyIntolerance`, `Procedure`).
   - Enforce read-only access (`BEGIN READ ONLY` + SELECT-only role for SQL, or read-only API scopes). Declare exact `Capability` flags; never fabricate "none" for absent data. Attach `Provenance.span` (`page`, `start`, `end`, `snippet`) for document sources.
   - Expose `register_providers(register)` and wire it via `MEDFLOW_PROVIDER_MODULES` (sidecar) or `create_app(providers=...)` (in-process Python).

3. Outbound DI (MedFlow Capabilities -> This Software):
   - Define a host-native `ClinicalDecisionSupportPort` interface + `MedFlowDecisionSupportAdapter` (typed from `openapi.json`, Bearer `DEV_TOKEN` from env, graceful degradation if unreachable) and register it in our DI container.
   - Wire: `POST /intake`, `GET /patients/{id}/packet` (surfacing `hypotheses`, `data_gaps`, `completeness`, `X-Cache`), clickable citation resolution (`GET /patients/{id}/resource/{type}/{fhir_id}` + `GET /evidence/{card_id}`), audited clinician confirm/dismiss (`POST /hypotheses/{id}/confirm|dismiss`), and `GET /connectors` + `GET /audit`.

4. Preserve every MedFlow invariant: never bypass `verify_packet`, never render uncited hypotheses, never strip `data_gaps`, never send PII (name/address/phone/next-of-kin) into reasoning, and never auto-apply directives.

5. Add contract & integration tests proving FHIR R4B validation, DI wiring, citation resolution, and graceful degradation, then run our full test/lint/typecheck suite.
```

See **[docs/AGENTIC_INTEGRATION.md](docs/AGENTIC_INTEGRATION.md)** for the full integration specification, Docker Compose / FastAPI / TypeScript DI recipes, verification checklist, and **[docs/examples/custom_provider_template.py](docs/examples/custom_provider_template.py)**.

---

## Highlights

- **Zero-fork dependency injection.** Drop a read-only `Provider` module into any repo and load it via `MEDFLOW_PROVIDER_MODULES` or `create_app(providers=...)` — auto-discovered by `/connectors` and immediately selectable at `/intake`.
- **Schema-agnostic connectors.** One `PostgresProvider` normalizes two deliberately divergent institution schemas (normalized one-table-per-resource vs. flat legacy single-table) into the *exact same* FHIR R4B subset.
- **Deterministic, verifier-gated reasoning.** Every surfaced hypothesis must cite `[ResourceType/id]` patient tags or evidence-card IDs; a model-free verifier re-checks every citation against the live cache and drops any hypothesis on the first unresolved reference.
- **Char-offset document provenance.** PDF citations record page plus exact `start`/`end` offsets and verbatim snippet, enforcing `page_text[start:end] == snippet` before a quote is trusted.
- **Five drug-safety knowledge sources.** RxNav (RxNorm), openFDA (FAERS + drug labels), DDInter (drug-drug interactions), AGS Beers 2023 (age-gated ≥65), and ACB (anticholinergic cognitive burden).
- **Honest absence & immutable audit.** Missing categories report as *unknown* (never *safe*), safety-critical data gaps downgrade hypothesis confidence, and every read/intake/decision writes an audit event.
- **100% core test coverage.** CI enforces a 100% statement-coverage gate across `fhir/`, `providers/`, `cache/`, `knowledge/`, and `reasoning/`, plus an OpenAPI schema drift guard.

---

## How it works

```text
 connectors            normalize            cache              reason                verify              serve
┌───────────┐        ┌──────────┐       ┌──────────┐      ┌────────────┐       ┌─────────────┐      ┌──────────┐
│ mock-FHIR │        │ FHIR R4B │       │ JSONB DB │      │  Gemini    │       │deterministic│      │ FastAPI  │
│ Postgres  │  ───►  │  subset  │ ───►  │  cache   │ ───► │ over tagged│ ───►  │  verifier   │ ───► │ /packet  │ ───► Host UI
│ PDF/HL7v2 │        │(validated│       │ + audit  │      │ flattening │       │ (drops un-  │      │  + chips │
│ Custom DI │        │ + spans) │       │ + TTL    │      │ + 5 sources│       │ resolvable) │      │          │
└───────────┘        └──────────┘       └──────────┘      └────────────┘       └─────────────┘      └──────────┘
                                                                 ▲
                                               RxNav · openFDA · DDInter · Beers 2023 · ACB
```

1. **Connectors** fetch records through a read-only `Provider` contract and validate to a 6-resource **FHIR R4B subset** at the boundary, preserving char-offset spans for documents.
2. **Cache + Audit** stores one JSONB row per resource with TTL refresh-on-read (`X-Cache: HIT | REFRESH | MISS`) and writes an immutable audit event on every read and action.
3. **Tagged Flattener** strips PII (keying on MRN + derived age) and renders clinical facts where every line is prefixed `[ResourceType/id]`. Raw FHIR JSON never enters the model prompt.
4. **Gemini Reasoning** consumes the tagged context and fetched knowledge **evidence cards**, returning structured hypotheses citing `[ResourceType/id]` tags and evidence-card IDs.
5. **Deterministic Verifier** (no AI) checks every citation against the live cache and verifies verbatim PDF quotes; any single bad citation drops the hypothesis, and zero survivors produce a clean abstention.
6. **`DecisionPacket` API** serves typed DTOs (`openapi.json`) rendered as cards with clickable citation chips and clinician confirm/dismiss controls.

---

## Quick start

**Prerequisites:** Python 3.12+, Node 22+ (Docker optional for the two seeded Postgres institutions).

### Option A — Instant local demo (zero Docker, built-in SQLite)

```bash
# 1. Backend
make backend-install
PYTHONPATH=backend DEV_TOKEN=dev-secret .venv/bin/uvicorn app.main:app --reload
# -> http://localhost:8000  (/docs for Swagger UI)

# 2. Frontend (in a second terminal)
cd frontend && npm ci
cp .env.example .env.local    # set NEXT_PUBLIC_API_TOKEN=dev-secret
npm run dev
# -> http://localhost:3001    (Clinician login: dr.wu@medflow.ca / password123)
```

### Option B — Full multi-institution Postgres stack

```bash
cp .env.example .env          # set DEV_TOKEN (GOOGLE_GENAI_API_KEY / OPENFDA_API_KEY optional)
docker compose up -d          # starts app_db + seeded institution_a (:5433) + institution_b (:5434)
make backend-install
make test                     # backend 100% coverage gate + frontend vitest suite
make lint                     # ruff + black + eslint + tsc
```

---

## API surface

| Endpoint | Purpose |
|---|---|
| `GET /patients/{id}/packet` | Verified `DecisionPacket` (hypotheses, citations, `data_gaps`, `completeness`, `X-Cache`) |
| `GET /patients/{id}/resource/{type}/{fhir_id}` | Resolve a patient-fact citation (includes PDF `source_span` when document-sourced) |
| `GET /evidence/{card_id}` | Resolve a knowledge citation to its clinical snippet and source reference URL |
| `POST /intake` | Ingest a patient from any built-in or DI-injected connector |
| `POST /patients/{id}/refresh` | Force a connector re-pull |
| `POST /hypotheses/{id}/confirm` \| `/dismiss` | Record an audited clinician decision |
| `GET /patients` · `GET /connectors` · `GET /audit` · `GET /health` | Patient roster, live connector probes, immutable audit log, backend health |

All clinical endpoints require a `Bearer <DEV_TOKEN>` header (supported in Swagger's *Authorize*). The token's hashed subject is recorded as the audit `actor`.

---

## Repository layout

- **`backend/`** — FastAPI service: FHIR R4B subset + flattener, read-only connector registry + dynamic DI loader (`MEDFLOW_PROVIDER_MODULES`), cache + audit, 5-source knowledge layer, Gemini reasoning + deterministic verifier, and OpenAPI contract tests.
- **`frontend/`** — Next.js 16 + TypeScript clinician UI (TanStack Query + generated `openapi-fetch` client) rendering decision packets, clickable citation drawers with PDF span highlights, connector intake, and audit logs.
- **`docs/`** — architecture, agentic integration & DI guide, connector contract, capabilities, data sources, deployment, and media assets.
- **`docker-compose.yml`** — Postgres services for the app database plus the two deliberately divergent seeded hospital schemas (`institution_a`, `institution_b`).

---

## Security & scope

- **Synthetic data only.** No real PHI anywhere in the repository or demo media.
- **Read-only institution access.** SQL connectors execute inside `BEGIN READ ONLY` with a `SELECT`-only role; no connector exposes a write path.
- **Data minimization.** Reasoning keys on MRN and derives age from DOB; name, address, phone, and next-of-kin are stripped before reasoning.
- **Known boundaries:** `HL7v2Provider` is a self-advertised PID-only scaffold; `PDFProvider` uses deterministic text-layer extraction (no OCR); geriatric rules cover AGS Beers 2023 (not STOPP/START); differential breadth is prompt/knowledge-driven while the verifier strictly enforces resolvability of every surfaced claim.

---

## Documentation

- [docs/AGENTIC_INTEGRATION.md](docs/AGENTIC_INTEGRATION.md) — copy-paste agentic integration prompt, two-way DI architecture, and stack recipes
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — end-to-end pipeline, components, and security posture
- [docs/CONNECTORS.md](docs/CONNECTORS.md) — `Provider` contract, multi-schema Postgres mappers, char-offset spans, and zero-fork DI
- [docs/CAPABILITIES.md](docs/CAPABILITIES.md) — deterministic verifier rules, confidence tiers, knowledge cards, and audit trail
- [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) — vendored datasets, licenses, and provenance
- [docs/DEPLOY.md](docs/DEPLOY.md) — container builds and Google Cloud Run deployment
- [CONTRIBUTING.md](CONTRIBUTING.md) · [DISCLAIMER.md](DISCLAIMER.md)

---

## License

MedFlow is released under the **[Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License (CC BY-NC-SA 4.0)](LICENSE)**. You are free to use, share, and build on it, provided you give credit to MedFlow as the source, do not use it for commercial purposes, and license derivative works under the same terms.
