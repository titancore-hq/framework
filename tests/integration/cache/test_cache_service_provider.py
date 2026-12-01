"""Exercise cache provider composition through the application lifecycle.

This boundary is documented in the owning module.
"""

from __future__ import annotations

from uuid import uuid4

import pytest

from titanspan import Application
from titanspan.cache import CacheServiceProvider, Repository
from titanspan.contracts.cache import CacheRepository
from titanspan.facades import Cache

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
ANSWER = 42


async def test_cache_provider_binds_repository_and_facade(
    redis_url: str,
) -> None:
    """Compose one cache repository and expose it through the facade.

    This boundary is documented in the owning module.
    """
    application = Application()
    application.register(
        CacheServiceProvider(
            redis_url,
            prefix=f"provider:{uuid4().hex}",
        ),
    )

    await application.startup()
    try:
        assert await Cache.put("answer", ANSWER)
        repository = await application.get(Repository)
        assert await Cache.repository() is repository
        assert await application.get(CacheRepository) is repository
        assert await application.get("cache") is repository
        assert await repository.get("answer") == ANSWER
        await repository.flush()
    finally:
        await application.shutdown()

    with pytest.raises(RuntimeError, match="Cache service is not configured"):
        await Cache.repository()
