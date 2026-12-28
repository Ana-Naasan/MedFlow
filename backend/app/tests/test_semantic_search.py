"""Tests for zero-fabrication semantic clinical search (engine + API + audit)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.reasoning.search import semantic_search


@pytest.fixture(autouse=True)
def required_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEV_TOKEN", "search-test-token")
    monkeypatch.setenv("GOOGLE_GENAI_API_KEY", "PLACEHOLDER")
    monkeypatch.setenv("OPENFDA_API_KEY", "PLACEHOLDER")


def test_semantic_search_expands_bleeding_query_and_preserves_pdf_spans() -> None:
    resources = [
        {
            "resourceType": "MedicationStatement",
            "id": "med-warfarin",
            "medicationCodeableConcept": {"text": "Warfarin"},
            "dosage": [{"text": "5 mg daily"}],
            "span": {
                "page": 2,
                "start": 143,
                "end": 183,
                "snippet": "Warfarin 5 mg oral Anticoagulant Daily",
            },
        },
        {
            "resourceType": "MedicationStatement",
            "id": "med-aspirin",
            "medicationCodeableConcept": {
                "coding": [{"display": "Aspirin 81 mg"}],
            },
        },
        {
            "resourceType": "Condition",
            "id": "cond-afib",
            "code": {"text": "Atrial fibrillation"},
        },
        {
            "resourceType": "Observation",
            "id": "obs-egfr",
            "code": {"coding": [{"code": "eGFR"}]},
            "valueString": "42 mL/min renal",
        },
        {
            "resourceType": "AllergyIntolerance",
            "id": "alg-pen",
            "code": {"text": "Penicillin"},
        },
        # Invalid / incomplete records are ignored safely.
        {"resourceType": "", "id": "missing-type"},
        {
            "resourceType": "Procedure",
            "id": "proc-1",
            "code": {"coding": ["not-a-mapping"]},
            "span": {"page": "bad"},
        },
    ]
    evidence = [
        {
            "id": "ddinter-warfarin-aspirin",
            "source": "DDInter",
            "snippet": "Warfarin and aspirin significantly increase major bleeding risk.",
            "ref_url": "https://ddinter.scbdd.com/",
        },
        {"id": "", "source": "Invalid", "snippet": "ignored"},
        {
            "id": "unrelated-card",
            "source": "Other",
            "snippet": "Dermatology topical cream instructions.",
        },
    ]

    result = semantic_search(
        patient_id="DEMO-001",
        query="bleeding risk blood thinner",
        resources=resources,
        evidence_cards=evidence,
        limit=5,
    )
    assert "bleeding & anticoagulation" in result.expanded_concepts
    refs = [hit.ref for hit in result.hits]
    assert "MedicationStatement/med-warfarin" in refs
    assert "ddinter-warfarin-aspirin" in refs
    assert "unrelated-card" not in refs

    warfarin_hit = next(h for h in result.hits if h.ref == "MedicationStatement/med-warfarin")
    assert warfarin_hit.source == "PDF"
    assert warfarin_hit.source_span is not None
    assert warfarin_hit.source_span.page == 2
    assert warfarin_hit.source_span.start == 143


def test_semantic_search_covers_concept_edge_cases_and_zero_fabrication() -> None:
    resources = [
        {
            "resourceType": "Condition",
            "id": "c-empty",
            "code": {"coding": [{"display": ""}, {"code": "  "}]},
        },
        {
            "resourceType": "Observation",
            "id": "obs-creatinine",
            "code": "not-a-mapping",
            "valueString": "creatinine renal",
        },
        {
            "resourceType": "AllergyIntolerance",
            "id": "alg-latex",
            "code": {"text": "Latex"},
        },
    ]
    # Direct lexical match without an ontology cluster
    res_latex = semantic_search(
        patient_id="P-1",
        query="latex",
        resources=resources,
        evidence_cards=[],
    )
    assert len(res_latex.hits) == 1
    assert res_latex.hits[0].ref == "AllergyIntolerance/alg-latex"
    assert res_latex.hits[0].source == "FHIR R4B"

    # Zero fabrication when nothing matches
    res_empty = semantic_search(
        patient_id="P-1",
        query="chemotherapy radiation",
        resources=resources,
        evidence_cards=[],
    )
    assert res_empty.hits == []


def test_search_endpoint_returns_cited_hits_and_logs_audit() -> None:
    headers = {"Authorization": "Bearer search-test-token"}
    with TestClient(app) as client:
        resp = client.post(
            "/patients/DEMO-001/search",
            json={"query": "anticholinergic falls in elderly", "limit": 6},
            headers=headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["patient_id"] == "DEMO-001"
        assert "anticholinergic / geriatric (Beers & ACB)" in body["expanded_concepts"]
        refs = [h["ref"] for h in body["hits"]]
        assert "MedicationStatement/med-amitriptyline" in refs
        assert "beers-amitriptyline-anticholinergic" in refs

        audit = client.get("/audit", headers=headers)
        assert audit.status_code == 200
        events = audit.json()
        assert any(
            e["event_type"] == "search_executed" and e["patient_id"] == "DEMO-001" for e in events
        )


def test_search_scopes_evidence_cards_per_patient_without_cross_patient_leak(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Patient A (unreturned meds) stays unchanged after Patient B caches drug evidence."""
    import asyncio

    from backend.app.cache import repo

    db_url = f"sqlite+aiosqlite:///{tmp_path / 'search_isolation.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    headers = {"Authorization": "Bearer search-test-token"}

    with TestClient(app) as client:

        async def _seed_patients() -> None:
            async with app.state.session_factory() as session:
                async with session.begin():
                    # Patient A: known patient with unreturned / no medications
                    await repo.upsert_resource(
                        session,
                        patient_id="SYNTH-A-NOMED",
                        resource_type="Patient",
                        resource_id="SYNTH-A-NOMED",
                        body={
                            "resourceType": "Patient",
                            "id": "SYNTH-A-NOMED",
                            "gender": "male",
                            "birthDate": "1955-06-10",
                        },
                        source_provider="synthetic",
                    )
                    await repo.upsert_resource(
                        session,
                        patient_id="SYNTH-A-NOMED",
                        resource_type="Condition",
                        resource_id="cond-htn",
                        body={
                            "resourceType": "Condition",
                            "id": "cond-htn",
                            "code": {"text": "Essential hypertension"},
                        },
                        source_provider="synthetic",
                    )
                    # Patient B: Warfarin (with RxCUI) + Aspirin + age >= 65
                    await repo.upsert_resource(
                        session,
                        patient_id="SYNTH-B-MED",
                        resource_type="Patient",
                        resource_id="SYNTH-B-MED",
                        body={
                            "resourceType": "Patient",
                            "id": "SYNTH-B-MED",
                            "gender": "female",
                            "birthDate": "1945-04-01",
                        },
                        source_provider="synthetic",
                    )
                    await repo.upsert_resource(
                        session,
                        patient_id="SYNTH-B-MED",
                        resource_type="MedicationStatement",
                        resource_id="med-warfarin-b",
                        body={
                            "resourceType": "MedicationStatement",
                            "id": "med-warfarin-b",
                            "medicationCodeableConcept": {
                                "text": "Warfarin",
                                "coding": [
                                    "ignored-non-mapping",
                                    {
                                        "system": "http://www.nlm.nih.gov/research/umls/rxnorm",
                                        "code": "11289",
                                        "display": "Warfarin 5 mg oral tablet",
                                    },
                                ],
                            },
                            "dosage": [{"text": "5 mg oral daily"}],
                        },
                        source_provider="synthetic",
                    )
                    await repo.upsert_resource(
                        session,
                        patient_id="SYNTH-B-MED",
                        resource_type="MedicationStatement",
                        resource_id="med-aspirin-b",
                        body={
                            "resourceType": "MedicationStatement",
                            "id": "med-aspirin-b",
                            "medicationCodeableConcept": {"text": "Aspirin"},
                            "dosage": [{"text": "81 mg oral daily"}],
                        },
                        source_provider="synthetic",
                    )

        async def _seed_global_evidence_cards() -> None:
            async with app.state.session_factory() as session:
                async with session.begin():
                    # Cards legitimately associated with Patient B (Warfarin + Aspirin)
                    await repo.upsert_evidence_card(
                        session,
                        evidence_id="ddinter-acetylsalicylic acid-warfarin",
                        kind="ddinter_interaction",
                        body={
                            "id": "ddinter-acetylsalicylic acid-warfarin",
                            "source": "DDInter",
                            "snippet": (
                                "DDInter: Acetylsalicylic acid + Warfarin -> "
                                "Major bleeding interaction."
                            ),
                            "ref_url": "https://ddinter.scbdd.com/",
                        },
                    )
                    await repo.upsert_evidence_card(
                        session,
                        evidence_id="openfda-warfarin-rxcui-hit",
                        kind="openfda_label",
                        body={
                            "id": "openfda-warfarin-rxcui-hit",
                            "source": "openFDA",
                            "snippet": "BOXED WARNING: Major hemorrhage risk.",
                            "ref_url": "https://api.fda.gov/drug/label.json?search=openfda.rxcui:11289",
                        },
                    )
                    await repo.upsert_evidence_card(
                        session,
                        evidence_id="openfda-aspirin-no-rxcui-ambiguous",
                        kind="openfda_adverse_event",
                        body={
                            "id": "openfda-aspirin-no-rxcui-ambiguous",
                            "source": "openFDA",
                            "snippet": "Gastrointestinal bleeding reported for aspirin.",
                            "ref_url": "https://api.fda.gov/drug/event.json?search=openfda.rxcui:",
                        },
                    )
                    # Counterexample 2: unrelated drug 98765 whose snippet mentions aspirin
                    await repo.upsert_evidence_card(
                        session,
                        evidence_id="openfda-98765-mentions-aspirin",
                        kind="openfda_label",
                        body={
                            "id": "openfda-98765-mentions-aspirin",
                            "source": "openFDA",
                            "snippet": "Avoid combination with aspirin due to bleeding risk.",
                            "ref_url": "https://api.fda.gov/drug/label.json?search=openfda.rxcui:98765",
                        },
                    )
                    # Unassociated card belonging to another patient (amitriptyline / unrelated)
                    await repo.upsert_evidence_card(
                        session,
                        evidence_id="acb:amitriptyline:score_3",
                        kind="acb_score",
                        body={
                            "id": "acb:amitriptyline:score_3",
                            "source": "ACB Scale",
                            "snippet": "Amitriptyline high anticholinergic bleeding risk decoy.",
                            "ref_url": "https://www.acbcalc.com/",
                        },
                    )
                    await repo.upsert_evidence_card(
                        session,
                        evidence_id="openfda-unrelated-metformin",
                        kind="openfda_label",
                        body={
                            "id": "openfda-unrelated-metformin",
                            "source": "openFDA",
                            "snippet": "Metformin lactic acidosis bleeding decoy.",
                            "ref_url": "https://api.fda.gov/drug/label.json?search=openfda.rxcui:6809",
                        },
                    )
                    # Duplicate of DEMO-001 static card id to ensure static dedupe path works
                    await repo.upsert_evidence_card(
                        session,
                        evidence_id="ddinter-warfarin-aspirin",
                        kind="ddinter_interaction",
                        body={
                            "id": "ddinter-warfarin-aspirin",
                            "source": "DDInter",
                            "snippet": "Duplicate static id.",
                            "ref_url": "https://ddinter.scbdd.com/",
                        },
                    )

        asyncio.run(_seed_patients())

        # Step 1 (before B's evidence cards): Patient A has 0 bleeding hits, 2 indexed resources
        before_a = client.post(
            "/patients/SYNTH-A-NOMED/search",
            json={"query": "bleeding risk", "limit": 10},
            headers=headers,
        )
        assert before_a.status_code == 200
        before_a_body = before_a.json()
        assert before_a_body["hits"] == []
        assert before_a_body["total_indexed"] == 2

        # Step 2: Populate global evidence_card store (simulating Patient B + other patients)
        asyncio.run(_seed_global_evidence_cards())

        # Step 3: Patient B gets positive hits for B's resources + exact associated cards,
        # omitting ambiguous/unassociated cards (including 98765 mentioning aspirin).
        resp_b = client.post(
            "/patients/SYNTH-B-MED/search",
            json={"query": "bleeding risk", "limit": 10},
            headers=headers,
        )
        assert resp_b.status_code == 200
        refs_b = [h["ref"] for h in resp_b.json()["hits"]]
        assert "MedicationStatement/med-warfarin-b" in refs_b
        assert "ddinter-acetylsalicylic acid-warfarin" in refs_b
        assert "openfda-warfarin-rxcui-hit" in refs_b
        assert "openfda-aspirin-no-rxcui-ambiguous" not in refs_b
        assert "openfda-98765-mentions-aspirin" not in refs_b
        assert "acb:amitriptyline:score_3" not in refs_b
        assert "openfda-unrelated-metformin" not in refs_b

        # Step 4 (after B's evidence cards): Patient A's result is completely unchanged!
        after_a = client.post(
            "/patients/SYNTH-A-NOMED/search",
            json={"query": "bleeding risk", "limit": 10},
            headers=headers,
        )
        assert after_a.status_code == 200
        after_a_body = after_a.json()
        assert after_a_body == before_a_body

        # Step 5: DEMO-001 still resolves its valid static sources cleanly without unrelated cards
        demo_resp = client.post(
            "/patients/DEMO-001/search",
            json={"query": "bleeding risk", "limit": 10},
            headers=headers,
        )
        assert demo_resp.status_code == 200
        demo_refs = [h["ref"] for h in demo_resp.json()["hits"]]
        assert "ddinter-warfarin-aspirin" in demo_refs
        assert "openfda-warfarin-interactions" in demo_refs
        assert "openfda-98765-mentions-aspirin" not in demo_refs
        assert "openfda-unrelated-metformin" not in demo_refs


def test_openfda_card_matcher_rejects_rxcui_prefix_and_snippet_mention_counterexamples() -> None:
    """Direct regression checks for both false-positive counterexamples."""
    from backend.app.api.search import _is_patient_openfda_card
    from backend.app.cache.models import EvidenceCard

    # Counterexample 1: patient RxCUI "123" must NOT match openfda.rxcui:12345
    prefix_card = EvidenceCard(
        id="openfda-12345",
        kind="openfda_label",
        body={
            "id": "openfda-12345",
            "source": "openFDA",
            "snippet": "WARNING: Major hemorrhage risk.",
            "ref_url": "https://api.fda.gov/drug/label.json?search=openfda.rxcui:12345",
        },
    )
    assert _is_patient_openfda_card(prefix_card, {"123"}) is False
    assert _is_patient_openfda_card(prefix_card, {"12345"}) is True

    # Counterexample 2: card for 98765 mentioning "aspirin" must NOT match aspirin patient (1191)
    snippet_mention_card = EvidenceCard(
        id="openfda-98765",
        kind="openfda_label",
        body={
            "id": "openfda-98765",
            "source": "openFDA",
            "snippet": "Avoid combination with aspirin.",
            "ref_url": "https://api.fda.gov/drug/label.json?search=openfda.rxcui:98765",
        },
    )
    assert _is_patient_openfda_card(snippet_mention_card, {"1191"}) is False
    assert _is_patient_openfda_card(snippet_mention_card, set()) is False
    assert _is_patient_openfda_card(snippet_mention_card, {"98765"}) is True

    # Ambiguous / missing RxCUI ref_url is omitted fail-closed
    ambiguous_card = EvidenceCard(
        id="openfda-empty",
        kind="openfda_event",
        body={
            "id": "openfda-empty",
            "source": "openFDA",
            "snippet": "Aspirin bleeding warning.",
            "ref_url": "https://api.fda.gov/drug/event.json?search=openfda.rxcui:",
        },
    )
    assert _is_patient_openfda_card(ambiguous_card, {"1191"}) is False


def test_extract_rxcuis_requires_exact_rxnorm_uri_and_supports_code_only_medication(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject non-RxNorm substring URIs and accept canonical code-only RxNorm statements."""
    import asyncio

    from backend.app.api.search import _extract_rxcuis
    from backend.app.cache import repo
    from backend.app.providers.postgres import _SYS_RXNORM

    spoofed_and_canonical = [
        {
            "resourceType": "MedicationStatement",
            "id": "med-spoofed-uri",
            "medicationCodeableConcept": {
                "coding": [
                    {
                        "system": "https://example.invalid/not-rxnorm",
                        "code": "123",
                    }
                ]
            },
        },
        {
            "resourceType": "MedicationStatement",
            "id": "med-canonical-code-only",
            "medicationCodeableConcept": {
                "coding": [
                    {
                        "system": _SYS_RXNORM,
                        "code": "11289",
                    }
                ]
            },
        },
    ]
    extracted = _extract_rxcuis(spoofed_and_canonical)
    assert "123" not in extracted
    assert extracted == {"11289"}

    # End-to-end API verification: code-only canonical RxNorm matches openFDA card,
    # while spoofed system URI https://example.invalid/not-rxnorm with code 123 does not.
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'rxnorm_uri_exact.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    headers = {"Authorization": "Bearer search-test-token"}

    with TestClient(app) as client:

        async def _seed() -> None:
            async with app.state.session_factory() as session:
                async with session.begin():
                    for res in spoofed_and_canonical:
                        await repo.upsert_resource(
                            session,
                            patient_id="SYNTH-CODE-ONLY",
                            resource_type="MedicationStatement",
                            resource_id=str(res["id"]),
                            body=res,
                            source_provider="synthetic",
                        )
                    await repo.upsert_evidence_card(
                        session,
                        evidence_id="openfda-rxcui-123-spoofed",
                        kind="openfda_label",
                        body={
                            "id": "openfda-rxcui-123-spoofed",
                            "source": "openFDA",
                            "snippet": "Spoofed bleeding warning for code 123.",
                            "ref_url": "https://api.fda.gov/drug/label.json?search=openfda.rxcui:123",
                        },
                    )
                    await repo.upsert_evidence_card(
                        session,
                        evidence_id="openfda-rxcui-11289-canonical",
                        kind="openfda_label",
                        body={
                            "id": "openfda-rxcui-11289-canonical",
                            "source": "openFDA",
                            "snippet": "Major bleeding risk warning.",
                            "ref_url": "https://api.fda.gov/drug/label.json?search=openfda.rxcui:11289",
                        },
                    )

        asyncio.run(_seed())
        resp = client.post(
            "/patients/SYNTH-CODE-ONLY/search",
            json={"query": "bleeding risk", "limit": 10},
            headers=headers,
        )
        assert resp.status_code == 200
        refs = [h["ref"] for h in resp.json()["hits"]]
        assert "openfda-rxcui-11289-canonical" in refs
        assert "openfda-rxcui-123-spoofed" not in refs
