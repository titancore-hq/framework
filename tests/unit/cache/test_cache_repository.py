"""Verify cache repository validation and Redis command delegation.

This boundary is documented in the owning module.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock

import pytest

from titanspan.cache import Repository
from titanspan.cache.exceptions import (
    CacheConfigurationError,
    CacheSerializationError,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from redis.asyncio import Redis

    from titanspan.contracts.cache import CacheTtl

pytestmark = pytest.mark.unit
ANSWER = 42
BATCH_DELETE_CALLS = 2


def make_client(
    keys: tuple[str | bytes, ...] = (),
) -> AsyncMock:
    """Create a Redis double with awaitable command methods.

    This boundary is documented in the owning module.
    """
    client = AsyncMock()
    client.get = AsyncMock(return_value=None)
    client.getdel = AsyncMock(return_value=b'j:"pulled"')
    client.mget = AsyncMock(return_value=[])
    client.set = AsyncMock(return_value=True)
    client.delete = AsyncMock(return_value=1)
    client.incrby = AsyncMock(return_value=ANSWER)
    client.exists = AsyncMock(return_value=1)
    client.aclose = AsyncMock()

    async def scan_iter(*, match: str) -> AsyncIterator[str | bytes]:
        """Yield the keys selected by the repository namespace scan.

        This boundary is documented in the owning module.
        """
        del match
        for key in keys:
            yield key

    client.scan_iter = scan_iter
    return client


def repository_for(
    client: AsyncMock,
    *,
    prefix: str = "test",
) -> Repository:
    """Create a repository around one typed Redis test double.

    This boundary is documented in the owning module.
    """
    return Repository(
        "redis://localhost:6379/15",
        prefix=prefix,
        client=cast("Redis", client),
    )


def test_repository_rejects_non_redis_configuration() -> None:
    """Reject unsupported transports and empty namespaces early.

    This boundary is documented in the owning module.
    """
    with pytest.raises(CacheConfigurationError, match="Redis URL"):
        Repository("postgresql://localhost/cache")

    with pytest.raises(CacheConfigurationError, match="key prefix"):
        Repository("redis://localhost:6379/15", prefix=":::")


@pytest.mark.anyio
async def test_repository_delegates_cache_operations() -> None:
    """Exercise repository operations and their Redis command branches.

    This boundary is documented in the owning module.
    """
    client = make_client((b"test:answer",))
    repository = repository_for(client)

    try:
        assert repository.prefix == "test"
        assert await repository.get("missing", "fallback") == "fallback"
        client.mget.return_value = [b'j:{"answer":42}', None]
        assert await repository.many(("answer", "missing")) == {
            "answer": {"answer": ANSWER},
            "missing": None,
        }
        assert await repository.many(()) == {}
        assert await repository.put("answer", ANSWER)
        assert await repository.put("timed", ANSWER, timedelta(seconds=1))
        assert await repository.put("expired", ANSWER, 0)
        assert await repository.put_many({"one": 1, "two": 2}, 1)
        assert not await repository.add("expired", ANSWER, 0)
        assert await repository.add("new", ANSWER, 1)
        assert await repository.add("forever", ANSWER)
        assert await repository.increment("counter", 2) == ANSWER
        assert await repository.decrement("counter") == ANSWER
        assert await repository.forever("saved", ANSWER)
        assert await repository.forget("saved")

        assert await repository.pull("saved") == "pulled"
        assert await repository.has("saved")
        client.exists.return_value = 0
        assert await repository.missing("saved")

        client.get.return_value = None
        assert await repository.remember("remembered", 1, lambda: ANSWER) == (
            ANSWER
        )

        async def callback() -> int:
            """Return an asynchronously computed cache value.

            This boundary is documented in the owning module.
            """
            return ANSWER

        assert await repository.remember_forever("forever", callback) == ANSWER
        assert await repository.sear("searched", callback) == ANSWER
        assert await repository.flush()
    finally:
        await repository.close()
        await repository.close()

    with pytest.raises(RuntimeError, match="closed"):
        await repository.has("answer")


@pytest.mark.anyio
async def test_repository_flushes_large_namespaces_in_batches() -> None:
    """Delete large namespaces in bounded Redis command batches.

    This boundary is documented in the owning module.
    """
    client = make_client(tuple(f"test:key-{index}" for index in range(501)))
    repository = repository_for(client)

    try:
        assert await repository.flush()
        assert client.delete.await_count == BATCH_DELETE_CALLS
    finally:
        await repository.close()


@pytest.mark.anyio
async def test_repository_rejects_invalid_values_and_counters() -> None:
    """Reject unsafe values, malformed Redis payloads, and bad counters.

    This boundary is documented in the owning module.
    """
    client = make_client()
    repository = repository_for(client)

    try:
        with pytest.raises(CacheSerializationError, match="JSON-compatible"):
            await repository.put("object", object())
        with pytest.raises(TypeError, match="TTL"):
            await repository.put(
                "boolean-ttl",
                ANSWER,
                cast("CacheTtl", True),
            )
        with pytest.raises(TypeError, match="TTL"):
            await repository.put(
                "text-ttl",
                ANSWER,
                cast("CacheTtl", "bad"),
            )
        with pytest.raises(TypeError, match="counters"):
            await repository.increment("counter", cast("int", True))
        with pytest.raises(TypeError, match="counters"):
            await repository.decrement("counter", cast("int", 1.5))

        assert await repository.put("bytes-value", b"hi")
        client.get.return_value = b"b:aGk="
        assert await repository.get("bytes") == b"hi"
        client.get.return_value = b"b:not-base64"
        with pytest.raises(CacheSerializationError, match="serialization"):
            await repository.get("invalid-bytes")
        client.get.return_value = b"not-json"
        with pytest.raises(CacheSerializationError, match="serialization"):
            await repository.get("invalid-json")
    finally:
        await repository.close()
