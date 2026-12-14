"""Exercise cache provider composition through the application lifecycle.

This boundary is documented in the owning module.
"""

from __future__ import annotations

from uuid import uuid4

import pytest

from titancore import Application
from titancore.cache import CacheServiceProvider, Repository
from titancore.config import Repository as ConfigRepository
from titancore.contracts.cache import CacheRepository
from titancore.facades import Cache

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
ANSWER = 42


async def test_cache_provider_binds_repository_and_facade(
    redis_url: str,
) -> None:
    """Compose one cache repository and expose it through the facade.

    This boundary is documented in the owning module.
    """
    application = Application()
    application.instance(
        ConfigRepository,
        ConfigRepository(
            {
                "cache": {
                    "url": redis_url,
                    "prefix": f"provider:{uuid4().hex}",
                }
            }
        ),
    )
    application.register(CacheServiceProvider())

    await application.startup()
    try:
        assert await Cache.put("answer", ANSWER)
        repository = await application.get(Repository)
        assert await Cache.repository() is repository
        assert await application.get(CacheRepository) is repository
        assert await application.get(CacheRepository) is repository
        assert await repository.get("answer") == ANSWER
        await repository.flush()
    finally:
        await application.shutdown()

    with pytest.raises(RuntimeError, match="Cache service is not configured"):
        await Cache.repository()


async def test_cache_provider_reads_application_configuration(
    redis_url: str,
) -> None:
    """Use configured connection and namespace without constructor settings.

    Real Redis operations verify the selected configuration boundary.
    """
    application = Application()
    application.instance(
        ConfigRepository,
        ConfigRepository(
            {"cache": {"url": redis_url, "prefix": f"configured:{uuid4().hex}"}}
        ),
    )
    application.register(CacheServiceProvider())
    async with application:
        repository = await application.get(Repository)
        await repository.put("configured", "yes")
        assert await repository.pull("configured") == "yes"
