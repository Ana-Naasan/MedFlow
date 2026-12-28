"""Zero-fabrication semantic clinical search across FHIR R4B resources & evidence cards.

Maps natural-language clinician queries (e.g. ``"bleeding risk"``, ``"blood thinner"``,
``"anticholinergic falls"``, ``"elderly confusion"``, ``"heart rhythm"``) onto
clinical concept clusters and scores only resolvable patient facts (PII-stripped
via ``reasoning_view``) and drug-safety evidence cards. Never fabricates hits and
preserves verbatim PDF ``Span`` provenance on document-sourced records.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence

from backend.app.dtos import SemanticSearchHit, SemanticSearchResponse, Span
from backend.app.fhir.subset import reasoning_view

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Curated clinical ontology clusters linking natural-language symptom/risk queries
# to pharmacological classes, drugs, ICD/RxNorm terminology, and safety guidelines.
_CONCEPT_CLUSTERS: dict[str, frozenset[str]] = {
    "bleeding_risk": frozenset(
        {
            "bleed",
            "bleeding",
            "hemorrhage",
            "haemorrhage",
            "bruising",
            "anticoagulant",
            "anticoagulation",
            "antiplatelet",
            "thinner",
            "thinners",
            "blood",
            "warfarin",
            "aspirin",
            "inr",
            "coagulation",
            "clot",
            "nsaid",
            "nsaids",
            "ddinter",
        }
    ),
    "anticholinergic_geriatric": frozenset(
        {
            "anticholinergic",
            "acb",
            "beers",
            "geriatric",
            "elderly",
            "older",
            "senior",
            "age",
            "fall",
            "falls",
            "delirium",
            "confusion",
            "cognitive",
            "drowsiness",
            "sedation",
            "amitriptyline",
            "tricyclic",
            "tca",
            "depression",
            "nightly",
        }
    ),
    "cardiovascular_rhythm": frozenset(
        {
            "heart",
            "cardiac",
            "cardiovascular",
            "rhythm",
            "arrhythmia",
            "atrial",
            "fibrillation",
            "afib",
            "i48",
            "hypertension",
            "pressure",
            "lisinopril",
            "warfarin",
        }
    ),
    "renal_metabolic": frozenset(
        {
            "kidney",
            "renal",
            "egfr",
            "creatinine",
            "potassium",
            "hyperkalemia",
            "metformin",
            "lisinopril",
            "diabetes",
            "glucose",
            "glycemic",
            "hba1c",
        }
    ),
    "drug_interaction": frozenset(
        {
            "interaction",
            "interactions",
            "major",
            "polypharmacy",
            "concurrent",
            "combination",
            "co",
            "prescription",
            "ddinter",
            "openfda",
            "label",
            "warning",
            "avoid",
            "risk",
        }
    ),
}

_CONCEPT_LABELS: dict[str, str] = {
    "bleeding_risk": "bleeding & anticoagulation",
    "anticholinergic_geriatric": "anticholinergic / geriatric (Beers & ACB)",
    "cardiovascular_rhythm": "cardiovascular & rhythm",
    "renal_metabolic": "renal & metabolic",
    "drug_interaction": "drug-drug interaction & safety",
}


def _tokenize(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(text.lower()))


def _expand_concepts(tokens: set[str]) -> list[str]:
    matched: list[str] = []
    for concept_key, vocab in _CONCEPT_CLUSTERS.items():
        if tokens & vocab:
            matched.append(concept_key)
    return matched


def _extract_span(resource: Mapping[str, object]) -> Span | None:
    raw = resource.get("span")
    if not isinstance(raw, Mapping):
        return None
    page = raw.get("page")
    start = raw.get("start")
    end = raw.get("end")
    snippet = raw.get("snippet")
    if (
        isinstance(page, int)
        and isinstance(start, int)
        and isinstance(end, int)
        and isinstance(snippet, str)
    ):
        return Span(page=page, start=start, end=end, snippet=snippet)
    return None


def _resource_title_and_text(resource: Mapping[str, object]) -> tuple[str, str]:
    rtype = str(resource.get("resourceType", "Resource"))
    rid = str(resource.get("id", "unknown"))
    safe = reasoning_view(dict(resource))
    parts: list[str] = [rtype, rid]

    title = f"{rtype}/{rid}"
    if rtype == "MedicationStatement":
        concept = safe.get("medicationCodeableConcept")
        med_name = _concept_display(concept) or rid
        dosage_list = safe.get("dosage")
        dose = ""
        if isinstance(dosage_list, list) and dosage_list and isinstance(dosage_list[0], Mapping):
            dose = str(dosage_list[0].get("text", "")).strip()
        title = f"{med_name} ({dose})" if dose else med_name
        parts.extend([med_name, dose])
    elif rtype == "Condition":
        cond_name = _concept_display(safe.get("code")) or rid
        title = cond_name
        parts.append(cond_name)
    elif rtype == "Observation":
        obs_name = _concept_display(safe.get("code")) or rid
        title = obs_name
        parts.append(obs_name)
    elif rtype == "AllergyIntolerance":
        allergy_name = _concept_display(safe.get("code")) or rid
        title = f"Allergy: {allergy_name}"
        parts.append(allergy_name)

    span = _extract_span(resource)
    if span is not None:
        parts.append(span.snippet)

    # Flatten remaining safe scalar strings for full clinical recall (PII already stripped).
    parts.extend(_collect_strings(safe))
    snippet = span.snippet if span is not None else " · ".join(p for p in parts[:3] if p)
    return title, f"{snippet} {' '.join(parts)}"


def _concept_display(concept: object) -> str:
    if not isinstance(concept, Mapping):
        return ""
    text = concept.get("text")
    if isinstance(text, str) and text.strip():
        return text.strip()
    coding = concept.get("coding")
    if isinstance(coding, list):
        for entry in coding:
            if isinstance(entry, Mapping):
                display = entry.get("display") or entry.get("code")
                if isinstance(display, str) and display.strip():
                    return display.strip()
    return ""


def _collect_strings(obj: object) -> list[str]:
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, Mapping):
        for val in obj.values():
            out.extend(_collect_strings(val))
    elif isinstance(obj, list):
        for item in obj:
            out.extend(_collect_strings(item))
    return out


def _score_document(
    query_tokens: set[str],
    query_concepts: list[str],
    doc_tokens: set[str],
) -> tuple[float, list[str]]:
    direct_overlap = len(query_tokens & doc_tokens)
    direct_score = direct_overlap / max(len(query_tokens), 1)

    matched_labels: list[str] = []
    concept_hits = 0
    for key in query_concepts:
        vocab = _CONCEPT_CLUSTERS[key]
        shared = len(doc_tokens & vocab)
        if shared > 0:
            matched_labels.append(_CONCEPT_LABELS[key])
            # Dampen large token counts with log scaling for stable 0..1 ranking.
            concept_hits += min(1.0, math.log1p(shared) / math.log1p(4))

    if direct_overlap == 0 and not matched_labels:
        return 0.0, []

    concept_score = concept_hits / max(len(query_concepts), 1) if query_concepts else 0.0
    combined = min(0.99, round(0.45 * direct_score + 0.55 * concept_score, 2))
    return max(combined, 0.15), matched_labels


def semantic_search(
    *,
    patient_id: str,
    query: str,
    resources: Sequence[Mapping[str, object]],
    evidence_cards: Sequence[Mapping[str, object]],
    limit: int = 8,
) -> SemanticSearchResponse:
    """Rank cited patient FHIR resources and knowledge cards for a clinical query."""
    query_tokens = _tokenize(query)
    query_concepts = _expand_concepts(query_tokens)
    hits: list[SemanticSearchHit] = []

    for resource in resources:
        rtype = str(resource.get("resourceType", ""))
        rid = str(resource.get("id", ""))
        if not rtype or not rid:
            continue
        title, searchable = _resource_title_and_text(resource)
        doc_tokens = _tokenize(searchable)
        score, concepts = _score_document(query_tokens, query_concepts, doc_tokens)
        if score <= 0.0:
            continue
        span = _extract_span(resource)
        snippet = span.snippet if span is not None else title
        boosted = min(0.99, round(score + (0.28 if span is not None else 0.08), 2))
        hits.append(
            SemanticSearchHit(
                id=f"{rtype}/{rid}",
                kind="resource",
                ref=f"{rtype}/{rid}",
                title=title,
                snippet=snippet,
                score=boosted,
                matched_concepts=concepts,
                source="PDF" if span is not None else "FHIR R4B",
                source_span=span,
            )
        )

    for card in evidence_cards:
        cid = str(card.get("id", ""))
        if not cid:
            continue
        source = str(card.get("source", "Knowledge"))
        snippet = str(card.get("snippet", ""))
        ref_url = card.get("ref_url")
        doc_tokens = _tokenize(f"{cid} {source} {snippet}")
        score, concepts = _score_document(query_tokens, query_concepts, doc_tokens)
        if score <= 0.0:
            continue
        hits.append(
            SemanticSearchHit(
                id=cid,
                kind="evidence",
                ref=cid,
                title=f"{source} — {cid}",
                snippet=snippet,
                score=score,
                matched_concepts=concepts,
                source=source,
                ref_url=str(ref_url) if isinstance(ref_url, str) else None,
            )
        )

    hits.sort(key=lambda h: (-h.score, h.kind != "resource", h.ref))
    return SemanticSearchResponse(
        patient_id=patient_id,
        query=query,
        expanded_concepts=[_CONCEPT_LABELS[k] for k in query_concepts],
        hits=hits[:limit],
        total_indexed=len(resources) + len(evidence_cards),
    )
