"""Compose the Redis cache repository through the application container.

The application scope owns one lazy Redis client and its namespace.
"""

from __future__ import annotations

from collections.abc import AsyncIterator  # noqa: TC003

from titanspan.cache.repository import Repository
from titanspan.container import Provider, Scope, provide
from titanspan.contracts.cache import CacheRepository


class CacheServiceProvider(Provider):
    """Register one Redis cache repository for an application.

    The container creates and closes the repository in application scope.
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
        self.alias_service(Repository, CacheRepository)
        self.alias_service(Repository, "cache")

    @provide(scope=Scope.APP)
    async def cache(self) -> AsyncIterator[Repository]:
        """Yield the application repository and close it at shutdown.

        Yields:
            The application-scoped Redis repository.
        """
        try:
            yield self._repository
        finally:
            await self._repository.close()


__all__ = ["CacheServiceProvider"]
