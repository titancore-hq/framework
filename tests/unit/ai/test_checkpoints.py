"""Verify checkpoint lifecycle and configuration without connecting clients.

Redis search's database restriction is validated before network setup.
"""

import pytest

from titancore.ai import AIError
from titancore.ai.checkpoints.redis import RedisCheckpointer
from titancore.cache import Repository

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


async def test_checkpoints_require_database_zero() -> None:
    """Reject a nonzero cache database before starting native index setup.

    The borrowed cache client remains owned by its repository.
    """
    cache = Repository("redis://localhost:6379/15")
    checkpoints = RedisCheckpointer(cache)
    try:
        with pytest.raises(AIError, match="database 0"):
            await checkpoints.get()
    finally:
        await checkpoints.close()
        await cache.close()


async def test_checkpoints_require_cache_and_reject_closed_use() -> None:
    """Fail clearly when persistence has no configured repository.

    Terminal cleanup prevents later resource creation.
    """
    checkpoints = RedisCheckpointer(None)
    with pytest.raises(AIError, match="cache repository"):
        await checkpoints.get()
    await checkpoints.close()
    await checkpoints.close()
    with pytest.raises(AIError, match="closed"):
        await checkpoints.get()
