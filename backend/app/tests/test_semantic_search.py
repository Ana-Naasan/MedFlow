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
