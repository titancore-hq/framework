"""Compose the Redis cache repository through the application container.

The application scope owns one lazy Redis client and its namespace.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, AsyncIterator  # noqa: TC003
from contextlib import asynccontextmanager

from titanspan.cache.repository import Repository

# The delegated factory resolver evaluates this parameter annotation.
from titanspan.config import Repository as ConfigRepository  # noqa: TC001
from titanspan.container import Provider, Scope
from titanspan.contracts.cache import CacheRepository


class CacheServiceProvider(Provider):
    """Register one Redis cache repository for an application.

    The container creates and closes the repository in application scope.
    """

    def __init__(
        self,
        url: str | None = None,
        *,
        prefix: str | None = None,
    ) -> None:
        """Create a Redis cache provider.

        Args:
            url: Redis, TLS Redis, or Unix-socket Redis connection URL.
            prefix: Namespace used by this application's cache values.
        """
        super().__init__()
        self._url = url
        self._prefix = prefix
        self.provide_service(
            self.provide_configured_cache
            if url is None
            else self.provide_cache,
            scope=Scope.APP,
        )
        self.alias_service(Repository, CacheRepository)
        self.alias_service(Repository, "cache")

    async def provide_cache(self) -> AsyncIterator[Repository]:
        """Yield the application repository and close it at shutdown.

        Yields:
            The application-scoped Redis repository.
        """
        if self._url is None:
            message = "An explicit Redis URL is required."
            raise ValueError(message)
        async with _cache_resource(
            self._url,
            self._prefix if self._prefix is not None else "titanspan:cache",
        ) as repository:
            yield repository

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
            self._prefix
            if self._prefix is not None
            else config.string("cache.prefix", "titanspan:cache"),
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
