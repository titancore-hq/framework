"""Compose the Redis cache client with Dishka.

The application container owns the client lifetime.
"""

from collections.abc import AsyncIterator

from pydantic import RedisDsn
from redis.asyncio import Redis

from titanspan.container import Provider, Scope, provide


class CacheProvider(Provider):
    """Provide a shared native Redis client.

    Parse the connection URL when the application registers the provider.
    """

    def __init__(self, cache_url: str) -> None:
        """Validate the cache connection URL.

        Args:
            cache_url: Redis connection URL.
        """
        super().__init__()
        self._cache_url = str(RedisDsn(cache_url))

    @provide(scope=Scope.APP)
    async def cache(self) -> AsyncIterator[Redis]:
        """Open and close the shared native Redis client.

        Yields:
            The cache client and its connection pool.
        """
        # redis-py leaves the optional URL keyword arguments untyped.
        client = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
            self._cache_url,
        )
        async with client:
            yield client
