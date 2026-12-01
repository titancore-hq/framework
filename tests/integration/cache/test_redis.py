"""Exercise the Redis cache repository through a real Redis server.

The integration boundary proves serialization, TTL, namespace, and lifecycle.
"""

from __future__ import annotations

from uuid import uuid4

import pytest

from titanspan.cache import Repository

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
COUNTER_INCREMENT = 2
REMEMBERED_VALUE = 7
ALTERNATE_VALUE = 8


async def test_repository_exposes_cache_operations(
    redis_url: str,
) -> None:
    """Store, retrieve, remember, increment, and clear Redis values.

    This boundary is documented in the owning module.
    """
    repository = Repository(redis_url, prefix=f"test:{uuid4().hex}")

    try:
        assert await repository.put("answer", {"value": 42})
        assert await repository.get("answer") == {"value": 42}
        assert await repository.has("answer")
        assert await repository.many(("answer", "missing")) == {
            "answer": {"value": 42},
            "missing": None,
        }
        assert await repository.add("answer", "ignored") is False
        assert await repository.add("new", "value")
        assert await repository.pull("new") == "value"
        assert await repository.pull("new", "fallback") == "fallback"
        assert await repository.put("counter", 0)
        assert await repository.increment("counter", COUNTER_INCREMENT) == (
            COUNTER_INCREMENT
        )
        assert await repository.decrement("counter") == 1
        assert (
            await repository.remember(
                "remembered",
                10,
                lambda: REMEMBERED_VALUE,
            )
            == REMEMBERED_VALUE
        )
        assert (
            await repository.remember(
                "remembered",
                10,
                lambda: ALTERNATE_VALUE,
            )
            == REMEMBERED_VALUE
        )
        assert (
            await repository.remember_forever(
                "forever",
                lambda: "value",
            )
            == "value"
        )
        assert await repository.put("expiring", "value", 0)
        assert await repository.missing("expiring")
        assert await repository.flush()
        assert await repository.missing("answer")
        assert await repository.missing("forever")
    finally:
        await repository.close()


async def test_flush_treats_namespace_as_literal(redis_url: str) -> None:
    """Flush the configured prefix while preserving a neighboring prefix.

    Redis glob metacharacters are valid literal key characters.
    """
    stem = uuid4().hex
    owner = Repository(redis_url, prefix=f"{stem}*")
    neighbor = Repository(redis_url, prefix=f"{stem}-other")
    try:
        await owner.put("key", True)
        await neighbor.put("key", True)
        await owner.flush()
        assert await owner.missing("key")
        assert await neighbor.has("key")
    finally:
        await neighbor.flush()
        await neighbor.close()
        await owner.close()
