"""Provide opt-in PostgreSQL fixtures for database integration tests.

CI supplies an isolated pgvector service. Local runs can use the same fixture
by setting ``TITANSPAN_TEST_DATABASE_URL``.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from alembic import command

from titanspan.database import Database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

DATABASE_URL_ENV = "TITANSPAN_TEST_DATABASE_URL"
MIGRATIONS = Path(__file__).parent / "database_migrations"


@pytest.fixture
def postgres_url() -> str:
    """Read the PostgreSQL test URL or skip infrastructure-backed cases.

    Returns:
        The PostgreSQL Psycopg URL supplied by CI or the developer.
    """
    url = os.environ.get(DATABASE_URL_ENV)
    if not url:
        pytest.skip(f"Set {DATABASE_URL_ENV} to run PostgreSQL tests.")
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
