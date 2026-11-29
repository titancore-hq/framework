"""Verify the native SQLAlchemy and Redis service scopes.

Use connection objects without requiring a running database server.
"""

import pytest
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from titanspan import Application
from titanspan.data import DataProvider
from titanspan.dependencies import Scope

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_native_data_services() -> None:
    """Keep connection pools shared and database sessions request-scoped.

    Check that separate requests receive separate sessions.
    """
    provider = DataProvider(
        "postgresql+asyncpg://localhost/titanspan",
        "redis://localhost:6379/0",
    )
    async with Application(providers=(provider,)) as application:
        engine = await application.services.get(AsyncEngine)
        cache = await application.services.get(Redis)
        async with application.services(scope=Scope.REQUEST) as request:
            first = await request.get(AsyncSession)
            assert first.bind is engine
            assert first is await request.get(AsyncSession)
            assert cache is await request.get(Redis)
        async with application.services(scope=Scope.REQUEST) as request:
            assert first is not await request.get(AsyncSession)


@pytest.mark.parametrize(
    ("database_url", "cache_url", "message"),
    [
        (
            "sqlite+aiosqlite:///test.db",
            "redis://localhost",
            "The database URL must use",
        ),
        (
            "postgresql+asyncpg://localhost/test",
            "http://localhost",
            "URL scheme",
        ),
    ],
)
def test_data_provider_rejects_unsupported_urls(
    database_url: str,
    cache_url: str,
    message: str,
) -> None:
    """Reject unsupported infrastructure during application composition.

    Validate the URLs before the first request can resolve a client.
    """
    with pytest.raises(ValueError, match=message):
        DataProvider(database_url, cache_url)
