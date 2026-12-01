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

    Operations use the application selected for the current execution context.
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
    async def repository(cls) -> CacheRepository:
        """Resolve the resource owned by the selected application.

        A standalone caller can supply an explicit resource.
        """
        application = App.scoped_application()
        if application is None and cls._repository is not None:
            return cls._repository
        application = application or App.current_application()
        if application is None or not application.bound(CacheRepository):
            message = CACHE_NOT_CONFIGURED_ERROR
            raise RuntimeError(message)
        return await application.get(CacheRepository)

    @classmethod
    async def get(cls, key: str, default: object = None) -> object:
        """Retrieve one value or return the supplied default.

        Distinguish an absent key from a stored null value.
        """
        return await (await cls.repository()).get(key, default)

    @classmethod
    async def many(cls, keys: Iterable[str]) -> dict[str, object]:
        """Retrieve multiple values from the active repository.

        Include absent keys in the result with a null value.
        """
        return await (await cls.repository()).many(keys)

    @classmethod
    async def put(
        cls,
        key: str,
        value: object,
        ttl: CacheTtl = None,
    ) -> bool:
        """Store one value for the requested lifetime.

        A nonpositive TTL removes the key. An omitted TTL stores it
        indefinitely.
        """
        return await (await cls.repository()).put(key, value, ttl)

    @classmethod
    async def put_many(
        cls,
        values: Mapping[str, object],
        ttl: CacheTtl = None,
    ) -> bool:
        """Store multiple values for the requested lifetime.

        Apply one lifetime to all entries in the supplied mapping.
        """
        return await (await cls.repository()).put_many(values, ttl)

    @classmethod
    async def add(
        cls,
        key: str,
        value: object,
        ttl: CacheTtl = None,
    ) -> bool:
        """Store a value only when its key does not already exist.

        An existing entry keeps its value and expiration.
        """
        return await (await cls.repository()).add(key, value, ttl)

    @classmethod
    async def increment(cls, key: str, value: int = 1) -> int:
        """Increment one integer value.

        Create a missing counter from zero and return the updated integer.
        """
        return await (await cls.repository()).increment(key, value)

    @classmethod
    async def decrement(cls, key: str, value: int = 1) -> int:
        """Decrement one integer value.

        Create a missing counter from zero and return the updated integer.
        """
        return await (await cls.repository()).decrement(key, value)

    @classmethod
    async def forever(cls, key: str, value: object) -> bool:
        """Store one value without an expiration time.

        The key remains available until deletion or backend eviction.
        """
        return await (await cls.repository()).forever(key, value)

    @classmethod
    async def forget(cls, key: str) -> bool:
        """Remove one value and report whether it existed.

        Return false when the key was already absent.
        """
        return await (await cls.repository()).forget(key)

    @classmethod
    async def flush(cls) -> bool:
        """Remove values owned by the active repository namespace.

        Limit removal to the namespace owned by this repository.
        """
        return await (await cls.repository()).flush()

    @classmethod
    async def pull(cls, key: str, default: object = None) -> object:
        """Retrieve one value and remove it from the repository.

        Return the supplied default when the key is absent.
        """
        return await (await cls.repository()).pull(key, default)

    @classmethod
    async def has(cls, key: str) -> bool:
        """Determine whether one key exists.

        An existing key can contain a null value.
        """
        return await (await cls.repository()).has(key)

    @classmethod
    async def missing(cls, key: str) -> bool:
        """Determine whether one key does not exist.

        An existing key with a null value is still present.
        """
        return await (await cls.repository()).missing(key)

    @classmethod
    async def remember(
        cls,
        key: str,
        ttl: CacheTtl,
        callback: CacheCallback,
    ) -> object:
        """Retrieve a value or compute and store it for the requested TTL.

        Call the supplied function only on a miss in this operation.
        """
        return await (await cls.repository()).remember(key, ttl, callback)

    @classmethod
    async def remember_forever(
        cls,
        key: str,
        callback: CacheCallback,
    ) -> object:
        """Retrieve a value or compute and store it indefinitely.

        Compute a missing value without setting an expiration.
        """
        return await (await cls.repository()).remember_forever(key, callback)


__all__ = ["Cache"]
