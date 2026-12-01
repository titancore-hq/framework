"""Verify the cache facade delegates to an application repository.

The facade keeps cache access independent from the Redis implementation.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock

import pytest

from titanspan.facades import Cache

if TYPE_CHECKING:
    from datetime import timedelta

    from titanspan.contracts.cache import CacheRepository

pytestmark = pytest.mark.unit
ANSWER = 42
COUNTER_INCREMENT = 2


class FakeCache:
    """Provide a tiny repository double for facade delegation tests.

    This boundary is documented in the owning module.
    """

    def __init__(self) -> None:
        """Create an empty fake repository.

        This boundary is documented in the owning module.
        """
        self.values: dict[str, object] = {}

    async def get(self, key: str, default: object = None) -> object:
        """Return one stored value or its default.

        This boundary is documented in the owning module.
        """
        return self.values.get(key, default)

    async def put(
        self,
        key: str,
        value: object,
        ttl: int | float | timedelta | None = None,
    ) -> bool:
        """Store one value and report success.

        This boundary is documented in the owning module.
        """
        del ttl
        self.values[key] = value
        return True

    async def has(self, key: str) -> bool:
        """Report whether one key exists.

        This boundary is documented in the owning module.
        """
        return key in self.values

    async def forget(self, key: str) -> bool:
        """Remove one value and report whether it existed.

        This boundary is documented in the owning module.
        """
        return self.values.pop(key, None) is not None


@pytest.mark.anyio
async def test_cache_facade_forwards_to_active_repository() -> None:
    """Expose framework-shaped access through the active cache repository.

    This boundary is documented in the owning module.
    """
    repository = cast("CacheRepository", FakeCache())
    Cache.set_repository(repository)

    try:
        assert await Cache.put("answer", ANSWER)
        assert await Cache.get("answer") == ANSWER
        assert await Cache.has("answer")
        assert await Cache.forget("answer")
        assert not await Cache.has("answer")
    finally:
        Cache.set_repository(None)


@pytest.mark.anyio
async def test_cache_facade_forwards_every_repository_operation() -> None:
    """Keep every facade method as a thin repository delegation.

    This boundary is documented in the owning module.
    """
    mock = AsyncMock()
    repository = cast("CacheRepository", mock)
    mock.many.return_value = {"answer": ANSWER}
    mock.put_many.return_value = True
    mock.add.return_value = True
    mock.increment.return_value = 2
    mock.decrement.return_value = 1
    mock.forever.return_value = True
    mock.forget.return_value = True
    mock.flush.return_value = True
    mock.pull.return_value = ANSWER
    mock.has.return_value = True
    mock.missing.return_value = False
    mock.remember.return_value = ANSWER
    mock.remember_forever.return_value = ANSWER
    mock.sear.return_value = ANSWER
    Cache.set_repository(repository)

    async def callback() -> int:
        """Return one value for the facade callback boundary.

        This boundary is documented in the owning module.
        """
        return ANSWER

    try:
        assert await Cache.many(("answer",)) == {"answer": ANSWER}
        assert await Cache.put_many({"answer": ANSWER}, 1)
        assert await Cache.add("new", ANSWER, 1)
        assert (
            await Cache.increment(
                "counter",
                COUNTER_INCREMENT,
            )
            == COUNTER_INCREMENT
        )
        assert await Cache.decrement("counter") == 1
        assert await Cache.forever("forever", ANSWER)
        assert await Cache.forget("forever")
        assert await Cache.flush()
        assert await Cache.pull("answer") == ANSWER
        assert await Cache.has("answer")
        assert not await Cache.missing("answer")
        assert await Cache.remember("answer", 1, callback) == ANSWER
        assert await Cache.remember_forever("answer", callback) == ANSWER
        assert await Cache.sear("answer", callback) == ANSWER
    finally:
        Cache.set_repository(None)


def test_cache_facade_requires_an_active_repository() -> None:
    """Fail clearly when Redis has not been composed into the application.

    This boundary is documented in the owning module.
    """
    Cache.set_repository(None)

    with pytest.raises(RuntimeError, match="Cache service is not configured"):
        Cache.repository()
