"""Compose the Redis cache repository through the application container.

The application scope owns one lazy Redis client and its namespace.
"""

from __future__ import annotations

from collections.abc import AsyncIterator  # noqa: TC003

from titanspan.cache.repository import Repository
from titanspan.container import Provider, Scope, provide

# Provider return types are resolved at runtime.
from titanspan.contracts.cache import CacheRepository  # noqa: TC001
from titanspan.facades import Cache


class CacheServiceProvider(Provider):
    """Register one Redis cache repository for an application.

    This boundary is documented in the owning module.
    """

    def __init__(
        self,
        url: str = "redis://localhost:6379/0",
        *,
        prefix: str = "titanspan:cache",
    ) -> None:
        """Create a Redis cache provider.

        Args:
            url: Redis, TLS Redis, or Unix-socket Redis connection URL.
            prefix: Namespace used by this application's cache values.
        """
        super().__init__()
        self._repository = Repository(url, prefix=prefix)

    @provide(scope=Scope.APP)
    async def cache(self) -> AsyncIterator[Repository]:
        """Yield the application repository and close it at shutdown.

        Yields:
            The application-scoped Redis repository.
        """
        try:
            Cache.set_repository(self._repository)
            yield self._repository
        finally:
            try:
                await self._repository.close()
            finally:
                Cache.clear_repository(self._repository)

    @provide(scope=Scope.APP)
    def repository(self, cache: Repository) -> CacheRepository:
        """Expose the same application resource through its public contract.

        The concrete provider retains ownership of cleanup.
        """
        return cache


__all__ = ["CacheServiceProvider"]
