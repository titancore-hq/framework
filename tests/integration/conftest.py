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
from tests.fixtures.redis import (
    resolve_redis_url,
    start_local_redis,
)

from titanspan.database import Database

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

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


@pytest.fixture(scope="session")
def redis_url() -> Iterator[str]:
    """Resolve or start the Redis service used by cache integrations.

    Yields:
        A Redis URL isolated to the integration test database.

    Raises:
        RuntimeError: If no explicit, reachable, or disposable Redis exists.
    """
    url = resolve_redis_url()
    if url:
        yield url
        return

    server = start_local_redis()
    if server is None:
        message = (
            "No Redis test server was found. Start Redis, install the "
            "redis-server executable, or set TITANSPAN_TEST_REDIS_URL."
        )
        raise RuntimeError(message)

    try:
        yield server.url
    finally:
        server.close()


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
