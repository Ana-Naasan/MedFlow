"""Tests for dynamic provider dependency injection (MEDFLOW_PROVIDER_MODULES & create_app)."""

from __future__ import annotations

import sys
import types
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.providers.base import Capability, FetchResult, HealthStatus, Provider
from backend.app.providers.loader import (
    PROVIDER_MODULES_ENV,
    ProviderLoadError,
    load_provider_modules,
    register_providers_map,
)
from backend.app.providers.registry import build, list_connectors, register


class InjectedEhrProvider(Provider):
    id = "injected-ehr"
    capabilities = Capability.PATIENT | Capability.MEDICATIONS

    async def fetch_patient(self, patient_id: str) -> FetchResult:
        return FetchResult(
            bundle={
                "resourceType": "Bundle",
                "type": "searchset",
                "entry": [
                    {
                        "resource": {
                            "resourceType": "Patient",
                            "id": patient_id,
                            "gender": "female",
                            "birthDate": "1945-06-10",
                        }
                    }
                ],
            },
            source=self.id,
            fetched_at=datetime.now(UTC),
        )

    async def health_check(self) -> HealthStatus:
        return HealthStatus(ok=True, latency_ms=1.5)


@pytest.fixture(autouse=True)
def restore_registry():
    import backend.app.providers.registry as _reg

    snapshot = dict(_reg._REGISTRY)
    try:
        yield
    finally:
        _reg._REGISTRY.clear()
        _reg._REGISTRY.update(snapshot)


def test_load_provider_modules_returns_empty_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(PROVIDER_MODULES_ENV, raising=False)
    assert load_provider_modules() == []
    assert load_provider_modules("  ,  ") == []


def test_load_provider_modules_invokes_register_providers_hook(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mod_name = "_medflow_test_hook_provider"
    module = types.ModuleType(mod_name)

    def register_providers(register_fn) -> None:
        register_fn("host-ehr", InjectedEhrProvider)

    module.register_providers = register_providers  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, mod_name, module)
    monkeypatch.setenv(PROVIDER_MODULES_ENV, f" {mod_name} , ")

    loaded = load_provider_modules()

    assert loaded == ["host-ehr"]
    assert "host-ehr" in list_connectors()
    assert isinstance(build("host-ehr"), InjectedEhrProvider)


def test_load_provider_modules_supports_import_time_registration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mod_name = "_medflow_test_import_side_effect_provider"

    def fake_import(name: str):
        assert name == mod_name
        register("import-side-effect-ehr", InjectedEhrProvider)
        return types.ModuleType(mod_name)

    monkeypatch.setattr("backend.app.providers.loader.importlib.import_module", fake_import)

    loaded = load_provider_modules(mod_name)

    assert loaded == ["import-side-effect-ehr"]
    assert isinstance(build("import-side-effect-ehr"), InjectedEhrProvider)


def test_load_provider_modules_raises_on_missing_module() -> None:
    with pytest.raises(ProviderLoadError, match="Failed to import provider module"):
        load_provider_modules("definitely_nonexistent_medflow_module_xyz")


def test_load_provider_modules_raises_on_non_callable_hook(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mod_name = "_medflow_test_bad_hook_provider"
    module = types.ModuleType(mod_name)
    module.register_providers = "not-callable"  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, mod_name, module)

    with pytest.raises(ProviderLoadError, match="non-callable register_providers"):
        load_provider_modules(mod_name)


def test_load_provider_modules_wraps_hook_exceptions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mod_name = "_medflow_test_failing_hook_provider"
    module = types.ModuleType(mod_name)

    def register_providers(_register_fn) -> None:
        raise RuntimeError("boom")

    module.register_providers = register_providers  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, mod_name, module)

    with pytest.raises(ProviderLoadError, match="register_providers failed"):
        load_provider_modules(mod_name)


def test_register_providers_map_validates_inputs() -> None:
    assert register_providers_map({"custom-ehr": InjectedEhrProvider}) == ["custom-ehr"]
    assert isinstance(build("custom-ehr"), InjectedEhrProvider)

    with pytest.raises(ProviderLoadError, match="non-empty string"):
        register_providers_map({"   ": InjectedEhrProvider})

    with pytest.raises(ProviderLoadError, match="must be callable"):
        register_providers_map({"bad": "not-callable"})  # type: ignore[dict-item]


def test_create_app_injects_providers_into_live_connectors_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEV_TOKEN", "test-token")
    mod_name = "_medflow_test_env_hook"
    module = types.ModuleType(mod_name)
    module.register_providers = lambda reg: reg("env-ehr", InjectedEhrProvider)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, mod_name, module)
    monkeypatch.setenv(PROVIDER_MODULES_ENV, mod_name)

    injected_app = create_app(providers={"direct-ehr": InjectedEhrProvider})
    with TestClient(injected_app) as client:
        resp = client.get("/connectors", headers={"Authorization": "Bearer test-token"})

    assert resp.status_code == 200
    ids = {row["id"] for row in resp.json()}
    assert "env-ehr" in ids
    assert "direct-ehr" in ids
