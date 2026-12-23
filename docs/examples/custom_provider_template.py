"""Reference template for injecting a custom read-only MedFlow connector.

An agent or engineer integrating MedFlow into host software copies this file
into the host codebase, replaces the ``_fetch_from_host`` stub with read-only
queries against the host's database or API, and injects it without modifying
MedFlow core:

    PYTHONPATH=backend MEDFLOW_PROVIDER_MODULES=my_software.medflow_provider uvicorn app.main:app

Or in-process in Python (with ``MedFlow/backend`` on ``PYTHONPATH``):

    from app.main import create_app
    app = create_app(providers={"host-ehr": HostSoftwareProvider})

Invariants enforced by MedFlow's downstream pipeline:
- Read-only access only (e.g. ``BEGIN READ ONLY`` / SELECT-only role / read-only API token).
- Exact ``Capability`` bitflags: only advertise categories your source actually supplies;
  missing categories are surfaced as honest data gaps, never assumed "none".
- Validate against the 6-resource FHIR R4B subset: Patient, MedicationStatement,
  Condition, Observation, AllergyIntolerance, Procedure.
- For document sources (PDF/notes), attach ``Provenance.span`` with 1-based ``page``,
  char ``start``/``end``, and verbatim ``snippet`` (``page_text[start:end] == snippet``).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime

from app.providers.base import (
    Capability,
    ConnectorDataError,
    ConnectorUnavailable,
    FetchResult,
    HealthStatus,
    Provenance,
    Provider,
)


class HostSoftwareProvider(Provider):
    """Minimal read-only connector bridging host software records into MedFlow."""

    id = "host-ehr"
    # Advertise ONLY the categories your host source can reliably supply.
    capabilities = (
        Capability.PATIENT
        | Capability.MEDICATIONS
        | Capability.CONDITIONS
        | Capability.ALLERGIES
        | Capability.OBSERVATIONS
    )

    def __init__(self, *, base_url: str | None = None) -> None:
        self._base_url = base_url or "http://localhost:9000"

    async def fetch_patient(self, patient_id: str) -> FetchResult:
        if not patient_id.strip():
            raise ConnectorDataError("patient_id must be non-empty")

        try:
            raw = await self._fetch_from_host(patient_id)
        except ConnectionError as exc:
            raise ConnectorUnavailable(f"Host EHR unreachable: {exc}") from exc

        resources: list[dict[str, object]] = [
            {
                "resourceType": "Patient",
                "id": patient_id,
                "identifier": [{"system": "urn:mrn", "value": raw["mrn"]}],
                "gender": raw["gender"],
                "birthDate": raw["birth_date"],
            },
            *[
                {
                    "resourceType": "MedicationStatement",
                    "id": med["id"],
                    "status": "active",
                    "medicationCodeableConcept": {
                        "coding": [
                            {
                                "system": "http://www.nlm.nih.gov/research/umls/rxnorm",
                                "code": med["rxcui"],
                                "display": med["name"],
                            }
                        ],
                        "text": med["name"],
                    },
                    "subject": {"reference": f"Patient/{patient_id}"},
                }
                for med in raw.get("medications", [])
            ],
        ]

        provenance = [
            Provenance(
                resource_ref=f"{res['resourceType']}/{res['id']}",
                source_provider=self.id,
                source_record_id=str(res["id"]),
            )
            for res in resources
        ]

        return FetchResult(
            bundle={
                "resourceType": "Bundle",
                "type": "searchset",
                "entry": [{"resource": res} for res in resources],
            },
            source=self.id,
            fetched_at=datetime.now(UTC),
            partial=False,
            warnings=[],
            provenance=provenance,
            coverage={
                "patient": {"requested": True, "returned": True},
                "medications": {
                    "requested": True,
                    "returned": bool(raw.get("medications")),
                },
                "conditions": {"requested": True, "returned": False},
                "allergies": {"requested": True, "returned": False},
                "observations": {"requested": True, "returned": False},
            },
        )

    async def health_check(self) -> HealthStatus:
        start = time.perf_counter()
        # Replace with a lightweight read-only ping (SELECT 1 or GET /health).
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return HealthStatus(ok=True, latency_ms=latency_ms)

    async def _fetch_from_host(self, patient_id: str) -> dict[str, object]:
        """Replace with a read-only query against your host DB or API."""
        return {
            "mrn": f"MRN-{patient_id}",
            "gender": "female",
            "birth_date": "1945-04-12",
            "medications": [
                {"id": "med-1", "rxcui": "11289", "name": "Warfarin 5 MG Oral Tablet"},
                {"id": "med-2", "rxcui": "1191", "name": "Aspirin 81 MG Oral Tablet"},
            ],
        }


def register_providers(register: Callable[[str, Callable[..., Provider]], None]) -> None:
    """Entry point invoked automatically by ``MEDFLOW_PROVIDER_MODULES``."""
    register("host-ehr", HostSoftwareProvider)
