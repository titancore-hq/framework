"""Expose the active Redis cache repository facade.

The facade delegates cache operations to the application-owned repository.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from titanspan.contracts.cache import CacheRepository
from titanspan.facades.app import App

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from titanspan.contracts.cache import (
        CacheCallback,
        CacheTtl,
    )

CACHE_NOT_CONFIGURED_ERROR = "Cache service is not configured."


class Cache:
    """Provide framework-shaped access to the active cache repository.

    This boundary is documented in the owning module.
    """

    _repository: ClassVar[CacheRepository | None] = None

    @classmethod
    def set_repository(cls, repository: CacheRepository | None) -> None:
        """Set or clear the repository used by facade calls.

        Args:
            repository: Application-owned repository, or ``None`` to clear.
        """
        cls._repository = repository

    @classmethod
    def clear_repository(cls, repository: CacheRepository) -> None:
        """Release the facade reference owned by the closing provider.

        A later provider can already have selected its own repository.
        """
        if cls._repository is repository:
            cls._repository = None

    @classmethod
    def repository(cls) -> CacheRepository:
        """Return the active repository.

        Raises:
            RuntimeError: If no cache service has been composed.
        """
        if cls._repository is None:
            raise RuntimeError(CACHE_NOT_CONFIGURED_ERROR)
        return cls._repository

    @classmethod
    async def _resolve(cls) -> CacheRepository:
        """Resolve a lazy application cache on its first facade operation.

        Explicitly supplied repositories remain available to standalone callers.
        """
        if cls._repository is not None:
            return cls._repository
        return await App.get(CacheRepository)

    @classmethod
    async def get(cls, key: str, default: object = None) -> object:
        """Retrieve one value or return the supplied default.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).get(key, default)

    @classmethod
    async def many(cls, keys: Iterable[str]) -> dict[str, object]:
        """Retrieve multiple values from the active repository.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).many(keys)

    @classmethod
    async def put(
        cls,
        key: str,
        value: object,
        ttl: CacheTtl = None,
    ) -> bool:
        """Store one value for the requested lifetime.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).put(key, value, ttl)

    @classmethod
    async def put_many(
        cls,
        values: Mapping[str, object],
        ttl: CacheTtl = None,
    ) -> bool:
        """Store multiple values for the requested lifetime.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).put_many(values, ttl)

    @classmethod
    async def add(
        cls,
        key: str,
        value: object,
        ttl: CacheTtl = None,
    ) -> bool:
        """Store a value only when its key does not already exist.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).add(key, value, ttl)

    @classmethod
    async def increment(cls, key: str, value: int = 1) -> int:
        """Increment one integer value.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).increment(key, value)

    @classmethod
    async def decrement(cls, key: str, value: int = 1) -> int:
        """Decrement one integer value.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).decrement(key, value)

    @classmethod
    async def forever(cls, key: str, value: object) -> bool:
        """Store one value without an expiration time.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).forever(key, value)

    @classmethod
    async def forget(cls, key: str) -> bool:
        """Remove one value and report whether it existed.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).forget(key)

    @classmethod
    async def flush(cls) -> bool:
        """Remove values owned by the active repository namespace.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).flush()

    @classmethod
    async def pull(cls, key: str, default: object = None) -> object:
        """Retrieve one value and remove it from the repository.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).pull(key, default)

    @classmethod
    async def has(cls, key: str) -> bool:
        """Determine whether one key exists.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).has(key)

    @classmethod
    async def missing(cls, key: str) -> bool:
        """Determine whether one key does not exist.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).missing(key)

    @classmethod
    async def remember(
        cls,
        key: str,
        ttl: CacheTtl,
        callback: CacheCallback,
    ) -> object:
        """Retrieve a value or compute and store it for the requested TTL.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).remember(key, ttl, callback)

    @classmethod
    async def remember_forever(
        cls,
        key: str,
        callback: CacheCallback,
    ) -> object:
        """Retrieve a value or compute and store it indefinitely.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).remember_forever(key, callback)

    @classmethod
    async def sear(cls, key: str, callback: CacheCallback) -> object:
        """Retrieve or compute a value using framework's forever alias.

        This boundary is documented in the owning module.
        """
        return await (await cls._resolve()).sear(key, callback)


__all__ = ["Cache"]
