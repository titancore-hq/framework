"""Provide PostgreSQL fixtures for database integration tests.

CI supplies an isolated pgvector service. Local runs automatically use the
standard Unix-socket database and still accept an explicit override.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from alembic import command
from tests.fixtures.postgres import (
    DATABASE_NAME,
    DATABASE_URL_ENV,
    resolve_postgres_url,
)

from titanspan.database import Database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

MIGRATIONS = Path(__file__).parent / "database_migrations"


@pytest.fixture
def postgres_url() -> str:
    """Resolve the PostgreSQL URL and fail clearly when it is unavailable.

    Returns:
        The PostgreSQL Psycopg URL supplied by CI, a developer, or the local
        test database convention.
    """
    url = resolve_postgres_url()
    if not url:
        message = (
            "No PostgreSQL test database was found. Start a local "
            f"{DATABASE_NAME}"
            " database or set "
            f"{DATABASE_URL_ENV} to override discovery."
        )
        raise RuntimeError(message)
    return url


@pytest.fixture
async def postgres_database(postgres_url: str) -> AsyncIterator[Database]:
    """Apply the test migration and yield a connected database adapter.

    Args:
        postgres_url: PostgreSQL URL selected by the integration environment.

    Yields:
        Database configured for the test's pgvector schema.
    """
    database = Database(postgres_url)
    config = database.migration_config(script_location=MIGRATIONS)
    migration_applied = False
    try:
        await asyncio.to_thread(command.upgrade, config, "head")
        migration_applied = True
        yield database
    finally:
        await database.dispose()
        if migration_applied:
            await asyncio.to_thread(command.downgrade, config, "base")
