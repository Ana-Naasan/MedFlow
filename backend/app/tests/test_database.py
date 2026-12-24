"""Tests for database URL resolution, restart persistence, and fail-fast startup."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.database import get_db_url
from backend.app.main import app

_APP_DB_VARS = (
    "DATABASE_URL",
    "APP_DB_HOST",
    "APP_DB_PORT",
    "APP_DB_NAME",
    "APP_DB_USER",
    "APP_DB_PASSWORD",
)


def _clear_db_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in _APP_DB_VARS:
        monkeypatch.delenv(var, raising=False)


def test_get_db_url_defaults_to_in_memory_sqlite_when_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_db_env(monkeypatch)
    assert get_db_url() == "sqlite+aiosqlite:///:memory:"


def test_get_db_url_normalizes_explicit_postgres_schemes_and_beats_app_db_vars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_db_env(monkeypatch)
    monkeypatch.setenv("APP_DB_HOST", "ignored-host")

    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db.internal:5432/medflow")
    assert get_db_url() == "postgresql+asyncpg://u:p@db.internal:5432/medflow"

    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@db.internal:5432/medflow")
    assert get_db_url() == "postgresql+asyncpg://u:p@db.internal:5432/medflow"

    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///custom.db")
    assert get_db_url() == "sqlite+aiosqlite:///custom.db"


def test_get_db_url_builds_asyncpg_url_from_app_db_env_vars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_db_env(monkeypatch)
    monkeypatch.setenv("APP_DB_HOST", "app_db")
    monkeypatch.setenv("APP_DB_PORT", "5432")
    monkeypatch.setenv("APP_DB_NAME", "medflow_app")
    monkeypatch.setenv("APP_DB_USER", "med_user")
    monkeypatch.setenv("APP_DB_PASSWORD", "p@ss/word")

    assert get_db_url() == "postgresql+asyncpg://med_user:p%40ss%2Fword@app_db:5432/medflow_app"


def test_cache_and_audit_rows_survive_app_restart(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cached DecisionPacket and AuditEvent rows persist across an app restart."""
    _clear_db_env(monkeypatch)
    db_file = tmp_path / "medflow_persist.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file}")
    monkeypatch.setenv("DEV_TOKEN", "PLACEHOLDER")
    monkeypatch.setenv("GOOGLE_GENAI_API_KEY", "")
    monkeypatch.setenv("OPENFDA_API_KEY", "")
    headers = {"Authorization": "Bearer PLACEHOLDER"}

    # Boot 1: cold fetch populates cache + writes audit row.
    with TestClient(app) as client_1:
        r1 = client_1.get("/patients/pat-001/packet", headers=headers)
        assert r1.status_code == 200
        assert r1.headers["x-cache"] == "REFRESH"

    # Boot 2: fresh lifespan over the same DB serves HIT and retains Boot 1 audit rows.
    with TestClient(app) as client_2:
        r2 = client_2.get("/patients/pat-001/packet", headers=headers)
        assert r2.status_code == 200
        assert r2.headers["x-cache"] == "HIT"

        audit = client_2.get("/audit", headers=headers)
        assert audit.status_code == 200
        packet_events = [
            e
            for e in audit.json()
            if e["event_type"] == "resource_read" and e["resource_ref"] == "DecisionPacket/pat-001"
        ]
        assert len(packet_events) >= 2


def test_unreachable_configured_postgres_fails_visibly_on_startup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When Postgres is configured via APP_DB_*, an unreachable host must fail
    visibly at startup instead of silently falling back to in-memory SQLite."""
    _clear_db_env(monkeypatch)
    monkeypatch.setenv("APP_DB_HOST", "127.0.0.1")
    monkeypatch.setenv("APP_DB_PORT", "1")
    monkeypatch.setenv("APP_DB_NAME", "umraa_app")
    monkeypatch.setenv("APP_DB_USER", "umraa")
    monkeypatch.setenv("APP_DB_PASSWORD", "umraa")

    with pytest.raises(OSError):
        with TestClient(app):
            pass
