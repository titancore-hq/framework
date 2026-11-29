"""Manage native Cashews resources for one application.

JSON serialization keeps Redis cache values free of pickle decoding.
"""

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack

from cashews import Cache as NativeCache

from titanspan.cache.store import CacheStore, CacheStores
from titanspan.container import Provider, Scope, provide


class CacheStoresProvider(Provider):
    """Configure the fixed Redis and in-memory store choices.

    Connections are opened only when the native backend is used.
    """

    def __init__(self, url: str | None, memory_size: int, prefix: str) -> None:
        """Record validated cache settings.

        Args:
            url: Optional Redis URL.
            memory_size: Maximum number of entries in memory.
            prefix: Validated cache key namespace.
        """
        super().__init__()
        self._url = url
        self._memory_size = memory_size
        self._prefix = prefix

    @provide(scope=Scope.APP)
    async def stores(self) -> AsyncIterator[CacheStores]:
        """Create cache stores and release native resources on shutdown.

        When Redis is omitted, the default and memory selections coincide.
        """
        async with AsyncExitStack() as stack:
            memory = NativeCache()
            memory.setup(f"mem://?size={self._memory_size}")
            stack.push_async_callback(memory.close)
            local = CacheStore(memory, self._prefix)
            default = local
            if self._url is not None:
                redis = NativeCache()
                redis.setup(self._url, pickle_type="json", suppress=False)
                stack.push_async_callback(redis.close)
                default = CacheStore(redis, self._prefix)
            yield CacheStores(default, local)
