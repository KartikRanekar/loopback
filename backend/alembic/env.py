from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# Ensure the backend directory is on Python's import path.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings, validate_database_configuration
from app.db.base import Base
from app.db.models import Case, CaseActivity, CaseClarificationRequest
from app.db.session import build_asyncpg_engine_config

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode without opening a DB connection."""
    settings = get_settings()
    raw_url = validate_database_configuration(settings)
    cleaned_url, _ = build_asyncpg_engine_config(
        raw_url,
        db_ssl_mode=settings.db_ssl_mode,
        statement_cache_size=settings.db_statement_cache_size,
    )
    context.configure(
        url=cleaned_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    settings = get_settings()
    raw_url = validate_database_configuration(settings)
    cleaned_url, connect_args = build_asyncpg_engine_config(
        raw_url,
        db_ssl_mode=settings.db_ssl_mode,
        statement_cache_size=settings.db_statement_cache_size,
    )

    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = cleaned_url

    connectable = async_engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using the asyncpg engine."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
