"""Compose the Redis cache repository through the application container.

The application scope owns one lazy Redis client and its namespace.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, AsyncIterator  # noqa: TC003
from contextlib import asynccontextmanager

from titancore.cache.repository import Repository

# The delegated factory resolver evaluates this parameter annotation.
from titancore.config import Repository as ConfigRepository  # noqa: TC001
from titancore.container import Provider, Scope
from titancore.contracts.cache import CacheRepository


class CacheServiceProvider(Provider):
    """Register one Redis cache repository for an application.

    The container creates and closes the repository in application scope.
    """

    def __init__(self) -> None:
        """Create a Redis cache provider.

        Connection settings are read from ``cache.url`` and
        ``cache.prefix`` application configuration at resolution time.
        """
        super().__init__()
        self.provide_service(
            self.provide_configured_cache,
            scope=Scope.APP,
        )
        self.alias_service(Repository, CacheRepository)
        self.alias_service(Repository, "cache")

    async def provide_configured_cache(
        self, config: ConfigRepository
    ) -> AsyncIterator[Repository]:
        """Construct the cache from application configuration.

        Args:
            config: Application-owned configuration repository.

        Yields:
            Configured Redis cache repository.
        """
        async with _cache_resource(
            config.string("cache.url", "redis://localhost:6379/0"),
            config.string("cache.prefix", "titancore:cache"),
        ) as repository:
            yield repository


@asynccontextmanager
async def _cache_resource(url: str, prefix: str) -> AsyncGenerator[Repository]:
    """Pair repository construction and cleanup.

    Args:
        url: Redis connection URL.
        prefix: Application namespace.

    Yields:
        Application-owned cache repository.
    """
    repository = Repository(url, prefix=prefix)
    try:
        yield repository
    finally:
        await repository.close()


__all__ = ["CacheServiceProvider"]
