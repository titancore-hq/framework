"""Adapt the application cache connection to native Redis checkpoints.

Checkpoints use independent persistent keys rather than cache TTLs or flushes.
"""

from asyncio import Lock
from typing import cast
from urllib.parse import quote

from langgraph.checkpoint.redis.aio import AsyncRedisSaver

from titancore.ai.exceptions import (
    CACHE_REQUIRED_MESSAGE,
    CLOSED_MESSAGE,
    DATABASE_MESSAGE,
    AIError,
)
from titancore.cache.repository import Repository


class RedisCheckpointer:
    """Own one lazy native checkpoint adapter over a borrowed cache client.

    The cache repository retains connection-pool ownership.
    """

    def __init__(self, cache: Repository | None) -> None:
        """Retain the application cache without connecting to Redis.

        Args:
            cache: Redis repository owning the borrowed connection pool.
        """
        self._cache = cache
        self._saver: AsyncRedisSaver | None = None
        self._lock = Lock()
        self._closed = False

    async def get(self) -> AsyncRedisSaver:
        """Resolve the native checkpoint saver for execution adapters.

        Returns:
            Initialized saver with application-specific indexes and keys.
        """
        if self._closed:
            raise AIError(CLOSED_MESSAGE)
        if self._cache is None:
            raise AIError(CACHE_REQUIRED_MESSAGE)
        async with self._lock:
            if self._saver is None:
                cache = self._cache
                namespace = quote(cache.prefix, safe="")
                # This private handoff borrows the cache-owned native pool.
                client = cache._native_client()  # type: ignore  # noqa: SLF001
                pool = client.connection_pool
                settings = cast(
                    "dict[str, object]",
                    pool.connection_kwargs,  # type: ignore
                )
                if settings.get("db", 0) != 0:
                    raise AIError(DATABASE_MESSAGE)
                # Cache escaping cannot produce the reserved %40ai namespace.
                saver = AsyncRedisSaver(
                    redis_client=client,
                    checkpoint_prefix=f"%40ai:checkpoint:{namespace}",
                    checkpoint_write_prefix=(
                        f"%40ai:checkpoint-write:{namespace}"
                    ),
                )
                await saver.__aenter__()
                self._saver = saver
            return self._saver

    async def close(self) -> None:
        """Release adapter resources while retaining the borrowed pool.

        Cache cleanup remains owned by its existing service provider.
        """
        if self._closed:
            return
        self._closed = True
        if self._saver is not None:
            await self._saver.__aexit__(None, None, None)


__all__: list[str] = []
