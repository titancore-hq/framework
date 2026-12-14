"""Adapt the application cache connection to native Redis checkpoints.

Checkpoints use independent persistent keys rather than cache TTLs or flushes.
"""

from asyncio import Lock
from collections.abc import Mapping
from math import isfinite
from typing import Protocol, cast
from urllib.parse import quote

from langgraph.checkpoint.redis.aio import AsyncRedisSaver

from titancore.ai.exceptions import (
    CACHE_REQUIRED_MESSAGE,
    CLOSED_MESSAGE,
    DATABASE_MESSAGE,
    AIError,
)
from titancore.cache.repository import Repository
from titancore.config import Repository as ConfigRepository


class _ConnectionPool(Protocol):
    """Connection settings subset of the native Redis pool used here.

    The native pool attributes stay behind this narrow boundary.
    """

    connection_kwargs: dict[str, object]


class RedisCheckpointer:
    """Own one lazy native checkpoint adapter over a borrowed cache client.

    The cache repository retains connection-pool ownership.
    """

    def __init__(
        self,
        cache: Repository | None,
        configuration: Mapping[str, object] | None = None,
    ) -> None:
        """Retain the application cache without connecting to Redis.

        Args:
            cache: Redis repository owning the borrowed connection pool.
            configuration: Optional native retention policy.
        """
        settings = ConfigRepository(configuration or {})
        ttl = settings.get("checkpoints.ttl_minutes")
        if ttl is not None and (
            isinstance(ttl, bool)
            or not isinstance(ttl, (int, float))
            or ttl <= 0
            or not isfinite(ttl)
        ):
            message = "Checkpoint retention must be positive minutes."
            raise ValueError(message)
        self._ttl = (
            {
                "default_ttl": ttl,
                "refresh_on_read": settings.boolean(
                    "checkpoints.refresh_on_read", False
                ),
            }
            if ttl is not None
            else None
        )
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
                # This handoff borrows the cache-owned native pool.
                client = cache.native_client()
                pool = client.connection_pool
                pooled = cast("_ConnectionPool", pool)
                settings = pooled.connection_kwargs
                if settings.get("db", 0) != 0:
                    raise AIError(DATABASE_MESSAGE)
                # Cache escaping cannot produce the reserved %40ai namespace.
                saver = AsyncRedisSaver(
                    redis_client=client,
                    ttl=self._ttl,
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
