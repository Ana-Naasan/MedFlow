"""POST /patients/{patient_id}/search — cited semantic clinical search endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.auth import require_dev_token
from backend.app.api.packet import _patient_resources, get_db
from backend.app.cache import repo
from backend.app.cache.models import EvidenceCard
from backend.app.cache.store import get_evidence_cards
from backend.app.dtos import SemanticSearchRequest, SemanticSearchResponse
from backend.app.reasoning.search import semantic_search

search_router = APIRouter(
    prefix="/patients",
    tags=["search"],
    dependencies=[Depends(require_dev_token)],
)


@search_router.post("/{patient_id}/search", response_model=SemanticSearchResponse)
async def search_patient_record(
    patient_id: str,
    body: SemanticSearchRequest,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    subject: str = Depends(require_dev_token),  # noqa: B008
) -> SemanticSearchResponse:
    """Run audited, cited semantic clinical search over cached FHIR R4B records and evidence."""
    resources, _ = await _patient_resources(db, patient_id)

    # Search cached evidence cards + static evidence store without blocking on live network calls.
    cards_by_id: dict[str, dict[str, object]] = {}
    for card in get_evidence_cards(patient_id):
        cid = str(card.get("id", ""))
        if cid and cid not in cards_by_id:
            cards_by_id[cid] = dict(card)

    db_cards = (await db.execute(select(EvidenceCard))).scalars().all()
    for row in db_cards:
        if isinstance(row.body, dict) and row.id not in cards_by_id:
            cards_by_id[row.id] = dict(row.body)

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
        evidence_cards=list(cards_by_id.values()),
        limit=body.limit,
    )
