from __future__ import annotations

import os
from urllib.parse import quote_plus

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

_APP_DB_ENV_VARS = (
    "APP_DB_HOST",
    "APP_DB_PORT",
    "APP_DB_NAME",
    "APP_DB_USER",
    "APP_DB_PASSWORD",
)


class Base(DeclarativeBase):
    pass


def get_db_url() -> str:
    """Resolve the async SQLAlchemy database URL from environment configuration.

    Precedence:
    1. Explicit ``DATABASE_URL`` (normalising sync ``postgres(ql)://`` schemes
       to ``postgresql+asyncpg://``).
    2. ``APP_DB_*`` settings (matching ``.env.example`` and ``docker-compose.yml``)
       when any ``APP_DB_*`` variable is configured.
    3. In-memory SQLite fallback only when no database configuration is present
       (unit tests / zero-config local runs).
    """
    explicit = os.environ.get("DATABASE_URL", "").strip()
    if explicit:
        if explicit.startswith("postgresql://"):
            return explicit.replace("postgresql://", "postgresql+asyncpg://", 1)
        if explicit.startswith("postgres://"):
            return explicit.replace("postgres://", "postgresql+asyncpg://", 1)
        return explicit

    if any(os.environ.get(var, "").strip() for var in _APP_DB_ENV_VARS):
        host = os.environ.get("APP_DB_HOST", "").strip() or "localhost"
        port = os.environ.get("APP_DB_PORT", "").strip() or "5432"
        name = os.environ.get("APP_DB_NAME", "").strip() or "umraa_app"
        user = quote_plus(os.environ.get("APP_DB_USER", "").strip() or "umraa")
        password = quote_plus(os.environ.get("APP_DB_PASSWORD", "").strip() or "umraa")
        return f"postgresql+asyncpg://{user}:{password}@{host}:{port}/{name}"

    return "sqlite+aiosqlite:///:memory:"


def make_engine(url: str):
    return create_async_engine(url)


def make_session_factory(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
