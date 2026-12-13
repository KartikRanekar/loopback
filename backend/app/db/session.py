"""Database engine and async session factory for Supabase PostgreSQL (asyncpg)."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from functools import lru_cache
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from fastapi import status
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings, validate_database_configuration
from app.core.errors import AppError


def build_asyncpg_engine_config(
    raw_url: str,
    *,
    db_ssl_mode: str = "require",
    statement_cache_size: int | None = None,
) -> tuple[str, dict[str, Any]]:
    """Normalize a PostgreSQL URL for asyncpg and derive safe TLS & pooler connect_args.

    - Converts postgresql:// or postgres:// to postgresql+asyncpg://.
    - Extracts any ?sslmode=... query parameter into asyncpg `connect_args["ssl"]`
      so SQLAlchemy/asyncpg does not fail on libpq-only query keys.
    - Automatically disables asyncpg prepared statement caching when targeting the
      Supabase transaction pooler (port 6543) or when explicitly configured.
    """
    url = raw_url.strip()
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)

    parsed = urlparse(url)
    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    filtered_pairs: list[tuple[str, str]] = []
    url_ssl_mode: str | None = None

    for key, value in query_pairs:
        if key.lower() == "sslmode":
            url_ssl_mode = value.strip().lower()
        else:
            filtered_pairs.append((key, value))

    cleaned_url = urlunparse(parsed._replace(query=urlencode(filtered_pairs)))
    connect_args: dict[str, Any] = {}

    effective_ssl = url_ssl_mode or db_ssl_mode.strip().lower()
    is_local_host = (parsed.hostname or "").lower() in {"localhost", "127.0.0.1", "::1"}
    if effective_ssl and effective_ssl != "disable":
        if not is_local_host or url_ssl_mode is not None:
            connect_args["ssl"] = effective_ssl
    elif effective_ssl == "disable":
        connect_args["ssl"] = False

    # Supabase transaction pooler (port 6543 / PgBouncer transaction mode) does not
    # preserve prepared statements across connections.
    if statement_cache_size is not None:
        connect_args["statement_cache_size"] = statement_cache_size
    elif parsed.port == 6543:
        connect_args["statement_cache_size"] = 0

    return cleaned_url, connect_args


def _normalize_database_url(url: str) -> str:
    cleaned_url, _ = build_asyncpg_engine_config(url)
    return cleaned_url


@lru_cache
def get_engine() -> AsyncEngine | None:
    settings = get_settings()
    if not settings.database_url:
        return None

    cleaned_url, connect_args = build_asyncpg_engine_config(
        settings.database_url,
        db_ssl_mode=settings.db_ssl_mode,
        statement_cache_size=settings.db_statement_cache_size,
    )

    return create_async_engine(
        cleaned_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
    )


@lru_cache
def get_session_maker() -> async_sessionmaker[AsyncSession] | None:
    engine = get_engine()
    if engine is None:
        return None
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    settings = get_settings()
    try:
        validate_database_configuration(settings)
    except ValueError as exc:
        raise AppError(
            code="database_unavailable",
            message=str(exc),
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    session_maker = get_session_maker()
    if session_maker is None:
        raise AppError(
            code="database_unavailable",
            message="Database session factory is not initialized.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    async with session_maker() as session:
        yield session
