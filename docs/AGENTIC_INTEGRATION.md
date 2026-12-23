# Agentic Integration & Dependency Injection

MedFlow is designed to be wired into **any existing clinical software** — EHRs, pharmacy systems, telehealth portals, intake tools, or hospital backends in any language — by **copy-pasting a single prompt** into a coding agent running inside the target repository.

The agent connects to MedFlow's architecture, performs **two-way dependency injection** without forking MedFlow core, and exposes MedFlow's verified polypharmacy decision support capabilities to your host software.

![MedFlow Agentic Dependency Injection Architecture](media/architecture-di.svg)

---

## Copy-paste prompt

Copy the block below and paste it into your coding agent (Claude Code, Codex, Cursor, Windsurf, Antigravity, etc.) inside the repository you want to equip with MedFlow:

````text
Integrate N3 MedFlow (https://github.com/Ana-Naasan/MedFlow) into this codebase using clean dependency injection so this software gains verified, zero-fabrication polypharmacy decision support without forking MedFlow core.

Follow this exact sequence:

1. INSPECT THIS HOST CODEBASE FIRST
   - Identify our language, framework, dependency-injection mechanism (e.g. FastAPI Depends, NestJS/Angular DI, Spring @Service, Go constructor injection, React Context/TanStack Query), database/ORM/API layer, auth layer, and where patient records live (demographics, medications, conditions, allergies, labs/observations, procedures, or clinical PDFs/notes).
   - Inspect MedFlow's architecture and contracts from https://github.com/Ana-Naasan/MedFlow:
     * Provider contract: backend/app/providers/base.py (`Provider`, `Capability`, `FetchResult`, `Provenance`, `HealthStatus`, `ConnectorUnavailable`, `ConnectorDataError`)
     * Dynamic DI loader: backend/app/providers/loader.py (`MEDFLOW_PROVIDER_MODULES`, `register_providers(register)`, `register_providers_map`) and `create_app(providers=...)` in backend/app/main.py
     * Reference template: docs/examples/custom_provider_template.py
     * Reference multi-schema SQL adapter: backend/app/providers/postgres.py
     * 6-resource FHIR R4B boundary: backend/app/fhir/validate.py (Patient, MedicationStatement, Condition, Observation, AllergyIntolerance, Procedure)
     * Typed API & DTOs: backend/app/dtos.py and frontend/lib/api/openapi.json

2. CHOOSE THE INTEGRATION TOPOLOGY FOR OUR STACK
   - Non-Python or polyglot host (TypeScript/Node, Go, Java, Ruby, .NET, etc.): run MedFlow as a sidecar service (Docker Compose or standalone FastAPI) with our generated read-only Provider injected via `MEDFLOW_PROVIDER_MODULES`, and consume MedFlow over HTTP using its OpenAPI contract.
   - Python / FastAPI host: either run MedFlow as a sidecar OR inject our Provider directly in-process via `create_app(providers={"<host-name>": <HostProvider>})` / `register_providers_map(...)`.

3. PERFORM INBOUND DEPENDENCY INJECTION (HOST DATA -> MEDFLOW)
   - Create a read-only `<Host>Provider(Provider)` adapter (never modify MedFlow core) that reads from our database or internal API and normalizes into MedFlow's 6-resource FHIR R4B searchset bundle.
   - Enforce read-only access: SQL adapters MUST use `BEGIN READ ONLY` (e.g. `conn.transaction(readonly=True)`) and a SELECT-only DB role; API adapters MUST use read-only scopes. Never expose write methods.
   - Declare exact `Capability` bitflags (`PATIENT | MEDICATIONS | ...`) matching ONLY what our source actually supplies. Never fabricate "none" for absent categories; populate `coverage` and `partial=True` + `warnings` honestly.
   - For document/PDF sources, populate `Provenance.span = {page, start, end, snippet}` preserving `page_text[start:end] == snippet`.
   - Expose `def register_providers(register): register("<host-connector>", <HostProvider>)` and wire `MEDFLOW_PROVIDER_MODULES` (or `create_app(providers=...)`) in our local/container config.

4. PERFORM OUTBOUND DEPENDENCY INJECTION (MEDFLOW CAPABILITIES -> THIS INTERFACE)
   - Define a host-native port/interface (`ClinicalIntelligencePort`) and implement a `MedFlowAdapter` authenticated via Bearer `DEV_TOKEN` (from env, never hardcoded) with timeout + graceful degradation when MedFlow is unreachable.
   - Bind the adapter in our software's native DI container and expose these capabilities inside our existing interface:
     a) Semantic clinical search: `POST /patients/{patient_id}/search` — upgrade our search bar so natural-language clinical queries (`"bleeding risk"`, `"anticholinergic falls"`, `"heart rhythm"`) return ranked, cited FHIR resources, PDF spans, and drug-safety evidence cards
     b) Patient intake: `POST /intake` with `{connector: "<host-connector>", source_patient_id, patient_id}`
     c) Verified decision packet: `GET /patients/{patient_id}/packet` — surface `summary_markdown`, verified `hypotheses` (with `severity`, `confidence`, `citations`), `data_gaps`, `completeness`, and `X-Cache` status
     d) Source-citation resolution: clicking any search hit or citation chip MUST resolve via `GET /patients/{patient_id}/resource/{resource_type}/{resource_id}` (highlighting `source_span` when PDF-sourced) or `GET /evidence/{evidence_id}` (showing snippet + `ref_url`)
     e) Audited clinician decisions & observability: `POST /hypotheses/{id}/confirm|dismiss`, `GET /connectors`, and `GET /audit`

5. PRESERVE EVERY MEDFLOW SAFETY INVARIANT (NON-NEGOTIABLE)
   - Never bypass MedFlow's deterministic verifier (`verify_packet`) or display an uncited hypothesis or ungrounded search hit.
   - Never strip `data_gaps` or `completeness` from the UI; absence is "unknown", never "safe".
   - Never send PII (name, address, phone, next-of-kin) into reasoning or search indexing; key on MRN and DOB/age.
   - Never auto-apply clinical directives — MedFlow surfaces cited evidence; the clinician decides.

6. VERIFY END-TO-END BEFORE FINISHING
   - Add a contract test proving our injected `Provider` output passes `validate_fhir_resource` and reports honest `Capability` / `coverage`.
   - Add an integration test verifying DI wiring, semantic search, packet retrieval, citation resolution, and graceful abstention/degradation when MedFlow is unavailable.
   - Run all host tests, linters, and typechecks, and summarize the injected files, env vars, and verification results.
````

---

## How the two-way DI seam works

MedFlow keeps the boundary between **any host interface** (e.g. [PulseRx](../examples/interfaces/pulserx-workbench.html) dark pharmacy console or [CareBrief](../examples/interfaces/carebrief-triage.html) light telehealth portal) and **MedFlow's verified core** deliberately narrow so an agent can wire both sides in one pass without modifying MedFlow's source:

| Seam | Direction | Mechanism | Contract |
|---|---|---|---|
| **Inbound Connector DI** | Host data → MedFlow | `MEDFLOW_PROVIDER_MODULES=my_app.medflow_provider` (sidecar) **or** `create_app(providers={"my-ehr": MyProvider})` (in-process Python) | [`Provider`](../backend/app/providers/base.py) returning a 6-resource FHIR R4B `FetchResult` |
| **Outbound Capability DI** | MedFlow → Host interface | Generated typed client from [`openapi.json`](../frontend/lib/api/openapi.json) bound to a host DI port (`ClinicalIntelligencePort`) | `SemanticSearchResponse` + [`DecisionPacket`](../backend/app/dtos.py) + citation resolution |

---

## Concrete DI recipes

### 1. Sidecar + `MEDFLOW_PROVIDER_MODULES` (any host stack)

Drop a read-only adapter into your repo (start from [`docs/examples/custom_provider_template.py`](examples/custom_provider_template.py)), mount it on MedFlow's `PYTHONPATH`, and set one environment variable:

```yaml
# docker-compose.override.yml (in your host repo)
services:
  medflow:
    image: ghcr.io/ana-naasan/medflow-backend:latest # or build from MedFlow/backend/Dockerfile
    environment:
      DEV_TOKEN: ${MEDFLOW_TOKEN}
      DATABASE_URL: ${MEDFLOW_DATABASE_URL:-sqlite+aiosqlite:///./medflow.db}
      MEDFLOW_PROVIDER_MODULES: host_adapters.medflow_provider
      PYTHONPATH: /app:/adapters
      GOOGLE_GENAI_API_KEY: ${GOOGLE_GENAI_API_KEY:-}
      OPENFDA_API_KEY: ${OPENFDA_API_KEY:-}
    volumes:
      - ./host_adapters:/adapters/host_adapters:ro
    ports:
      - "8000:8000"
```

When MedFlow boots, [`load_provider_modules()`](../backend/app/providers/loader.py) imports `host_adapters.medflow_provider`, calls `register_providers(register)`, and your connector automatically appears in `GET /connectors` and becomes selectable in `POST /intake`.

### 2. In-process Python / FastAPI DI

With the MedFlow repository root on `PYTHONPATH`:

```python
from fastapi import FastAPI
from backend.app.main import create_app
from my_app.medflow_provider import MyHostProvider

medflow_app = create_app(providers={"my-host": MyHostProvider})

host_app = FastAPI()
host_app.mount("/medflow", medflow_app)
```

### 3. TypeScript / NestJS / Next.js outbound port DI

Generate a zero-drift client directly from MedFlow's OpenAPI schema:

```bash
npx openapi-typescript https://raw.githubusercontent.com/Ana-Naasan/MedFlow/main/frontend/lib/api/openapi.json \
  -o src/integrations/medflow/generated.ts
```

Then bind a typed adapter behind your host's port interface:

```ts
import createClient from "openapi-fetch"
import type { paths, components } from "./generated"

export type DecisionPacket = components["schemas"]["DecisionPacket"]
export type SemanticSearchResponse = components["schemas"]["SemanticSearchResponse"]

export interface ClinicalIntelligencePort {
  semanticSearch(patientId: string, query: string, limit?: number): Promise<SemanticSearchResponse | null>
  ingestPatient(sourcePatientId: string, patientId?: string): Promise<string>
  getDecisionPacket(patientId: string): Promise<DecisionPacket | null>
  resolveResource(patientId: string, type: string, resourceId: string): Promise<unknown>
  resolveEvidence(evidenceId: string): Promise<unknown>
}

export class MedFlowAdapter implements ClinicalIntelligencePort {
  private readonly api

  constructor(baseUrl: string, bearerToken: string, private readonly connector: string) {
    this.api = createClient<paths>({
      baseUrl,
      headers: { Authorization: `Bearer ${bearerToken}` },
    })
  }

  async semanticSearch(patientId: string, query: string, limit = 8): Promise<SemanticSearchResponse | null> {
    const { data } = await this.api.POST("/patients/{patient_id}/search", {
      params: { path: { patient_id: patientId } },
      body: { query, limit },
    })
    return data ?? null
  }

  async ingestPatient(sourcePatientId: string, patientId?: string): Promise<string> {
    const { data, error } = await this.api.POST("/intake", {
      body: { connector: this.connector, source_patient_id: sourcePatientId, patient_id: patientId },
    })
    if (error || !data) throw new Error("MedFlow intake failed")
    return data.patient_id
  }

  async getDecisionPacket(patientId: string): Promise<DecisionPacket | null> {
    const { data } = await this.api.GET("/patients/{patient_id}/packet", {
      params: { path: { patient_id: patientId } },
    })
    return data ?? null
  }

  async resolveResource(patientId: string, type: string, resourceId: string) {
    const { data } = await this.api.GET("/patients/{patient_id}/resource/{resource_type}/{resource_id}", {
      params: { path: { patient_id: patientId, resource_type: type, resource_id: resourceId } },
    })
    return data ?? null
  }

  async resolveEvidence(evidenceId: string) {
    const { data } = await this.api.GET("/evidence/{evidence_id}", {
      params: { path: { evidence_id: evidenceId } },
    })
    return data ?? null
  }
}
```

---

## Verification checklist for the integrating agent

Before concluding an integration, the agent should verify:

- [ ] **Read-only boundary:** the injected `Provider` opens only read-only connections (`BEGIN READ ONLY` / SELECT-only role / read-only API scopes).
- [ ] **FHIR R4B compliance:** every emitted resource passes `backend.app.fhir.validate.validate_fhir_resource`.
- [ ] **Honest capabilities:** `Provider.capabilities` matches the resource types actually queried; missing categories surface as `data_gaps`.
- [ ] **Citation resolution:** every UI hypothesis renders clickable chips backed by `/patients/{patient_id}/resource/{resource_type}/{resource_id}` and `/evidence/{evidence_id}`, with zero unverified claims displayed.
- [ ] **Audited decisions & graceful degradation:** confirm/dismiss calls pass bearer auth; if MedFlow is unreachable, the host app degrades cleanly without blocking clinical care.

---

> Research / demonstration software on **synthetic data only**. Not a medical device and not for clinical use. See [`DISCLAIMER.md`](../DISCLAIMER.md).
