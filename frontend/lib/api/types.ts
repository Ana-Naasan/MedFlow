/**
 * UI-friendly aliases and adapters over the generated OpenAPI contract
 * (`./generated.ts`). Matching DTOs are aliased directly to `components["schemas"]`
 * to avoid contract drift; types whose UI defaults or untyped backend payloads
 * differ keep explicit adapters here.
 */

import type { components } from "./generated";

/**
 * Source location for a citation snippet (e.g. a PDF page span).
 */
export type Span = components["schemas"]["Span"];

/**
 * A resolvable pointer to a real source backing a clinical claim.
 */
export type Citation = components["schemas"]["Citation"];

/**
 * A cited, tiered hypothesis. Adapts `citations` to required because the UI
 * enforces the "no resolvable citation -> not shown" invariant before rendering.
 */
export type Hypothesis = Omit<components["schemas"]["Hypothesis"], "citations"> & {
  citations: Citation[];
};

/**
 * Per-category documentation completeness.
 */
export type CategoryCompleteness = components["schemas"]["CategoryCompleteness"];

/**
 * The full decision packet returned by `GET /patients/{patient_id}/packet`.
 * Retains explicit array defaults for `hypotheses` and `data_gaps` while
 * inheriting the remaining schema fields from OpenAPI.
 */
export type DecisionPacket = Omit<
  components["schemas"]["DecisionPacket"],
  "hypotheses" | "data_gaps" | "cache_status"
> & {
  hypotheses: Hypothesis[];
  data_gaps: string[];
  cache_status: string | null;
};

/**
 * Response of `GET /evidence/{evidence_id}` — untyped in OpenAPI, so kept as an
 * explicit defensive UI shape matching `EvidenceBody`.
 */
export interface EvidenceSnippet {
  id: string;
  kind: string;
  ref: string;
  label: string;
  source?: string | null;
  snippet?: string | null;
  ref_url?: string | null;
}

/**
 * One entry from the immutable audit log (`GET /audit`), newest first.
 * Untyped in OpenAPI, so kept as an explicit UI shape.
 */
export interface AuditEvent {
  id: string;
  event_type: string;
  patient_id: string;
  resource_ref: string;
  actor: string;
  occurred_at: string;
}

/**
 * Body for `POST /intake`.
 */
export type IntakeRequest = components["schemas"]["IntakeRequest"];

/**
 * Response of `POST /intake`.
 */
export type IntakeResponse = components["schemas"]["IntakeResponse"];
