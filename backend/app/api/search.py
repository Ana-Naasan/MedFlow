"""POST /patients/{patient_id}/search — cited semantic clinical search endpoint."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from urllib.parse import parse_qs, urlparse

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.auth import require_dev_token
from backend.app.api.packet import _patient_resources, get_db
from backend.app.cache import repo
from backend.app.cache.models import EvidenceCard
from backend.app.cache.store import get_evidence_cards
from backend.app.dtos import SemanticSearchRequest, SemanticSearchResponse
from backend.app.knowledge.acb import lookup_acb
from backend.app.knowledge.beers import lookup_beers
from backend.app.knowledge.ddinter import find_interactions
from backend.app.knowledge.rxnav import DrugResolution
from backend.app.providers.postgres import _SYS_RXNORM
from backend.app.reasoning.knowledge_evidence import (
    extract_medication_names,
    patient_age_years,
)
from backend.app.reasoning.search import semantic_search

search_router = APIRouter(
    prefix="/patients",
    tags=["search"],
    dependencies=[Depends(require_dev_token)],
)

_OPENFDA_RXCUI_RE = re.compile(r"openfda\.rxcui:(\d+)")
_RXNORM_SYSTEM_URIS = frozenset({_SYS_RXNORM})


def _extract_rxcuis(resources: Sequence[Mapping[str, object]]) -> set[str]:
    """Collect exact numeric RxNorm codes from the patient's MedicationStatement resources."""
    codes: set[str] = set()
    for resource in resources:
        if resource.get("resourceType") != "MedicationStatement":
            continue
        concept = resource.get("medicationCodeableConcept")
        coding = concept.get("coding") if isinstance(concept, Mapping) else None
        if not isinstance(coding, list):
            continue
        for entry in coding:
            if not isinstance(entry, Mapping):
                continue
            system = str(entry.get("system", "")).strip().lower()
            code = str(entry.get("code", "")).strip()
            if code.isdigit() and system in _RXNORM_SYSTEM_URIS:
                codes.add(code)
    return codes


def _extract_openfda_rxcui(ref_url: str) -> str | None:
    """Return the exact numeric RxCUI from an openFDA search ref_url, or None if ambiguous."""
    search_values = parse_qs(urlparse(ref_url).query).get("search", [])
    if len(search_values) != 1:
        return None
    match = _OPENFDA_RXCUI_RE.fullmatch(search_values[0].strip())
    return match.group(1) if match else None


def _patient_known_card_ids(
    resources: Sequence[Mapping[str, object]],
    med_names: Sequence[str],
) -> set[str]:
    """Derive exact Beers/ACB/DDInter card IDs for this patient's own medications."""
    age_years = patient_age_years(resources)
    allowed_ids: set[str] = set()
    allowed_ids.update(s.id for s in lookup_beers(list(med_names), age_years).snippets)
    allowed_ids.update(s.id for s in lookup_acb(list(med_names), age_years).snippets)
    resolutions = [DrugResolution(input_name=name, name=name, resolved=True) for name in med_names]
    allowed_ids.update(i.evidence_id for i in find_interactions(resolutions))
    return allowed_ids


def _is_patient_openfda_card(row: EvidenceCard, rxcuis: set[str]) -> bool:
    """Match a cached openFDA card only by exact structured RxCUI equality."""
    if not rxcuis or not row.kind.startswith("openfda") or not isinstance(row.body, dict):
        return False
    ref_url = row.body.get("ref_url")
    if not isinstance(ref_url, str):
        return False
    card_rxcui = _extract_openfda_rxcui(ref_url)
    return card_rxcui is not None and card_rxcui in rxcuis


async def _patient_evidence_cards(
    db: AsyncSession,
    patient_id: str,
    resources: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    """Return only evidence cards reliably associated with ``patient_id``.

    Preserves valid per-patient static cards and includes cached DB cards only via
    exact canonical Beers/ACB/DDInter IDs or exact structured openFDA RxCUI equality.
    Ambiguous or unassociated global cards are omitted fail-closed.
    """
    cards_by_id: dict[str, dict[str, object]] = {}
    for card in get_evidence_cards(patient_id):
        cid = str(card.get("id", ""))
        if cid and cid not in cards_by_id:
            cards_by_id[cid] = dict(card)

    med_names = extract_medication_names(resources)
    rxcuis = _extract_rxcuis(resources)
    if not med_names and not rxcuis:
        return list(cards_by_id.values())

    allowed_ids = _patient_known_card_ids(resources, med_names) if med_names else set()

    db_cards = (await db.execute(select(EvidenceCard))).scalars().all()
    for row in db_cards:
        if not isinstance(row.body, dict) or row.id in cards_by_id:
            continue
        if row.id in allowed_ids or _is_patient_openfda_card(row, rxcuis):
            cards_by_id[row.id] = dict(row.body)

    return list(cards_by_id.values())


@search_router.post("/{patient_id}/search", response_model=SemanticSearchResponse)
async def search_patient_record(
    patient_id: str,
    body: SemanticSearchRequest,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    subject: str = Depends(require_dev_token),  # noqa: B008
) -> SemanticSearchResponse:
    """Run audited, cited semantic clinical search over cached FHIR R4B records and evidence."""
    resources, _ = await _patient_resources(db, patient_id)
    evidence_cards = await _patient_evidence_cards(db, patient_id, resources)

    await repo.write_audit_event(
        db,
        event_type="search_executed",
        resource_ref=f"search:{body.query.strip()[:80]}",
        actor=subject,
        patient_id=patient_id,
    )
    return semantic_search(
        patient_id=patient_id,
        query=body.query,
        resources=resources,
        evidence_cards=evidence_cards,
        limit=body.limit,
    )
