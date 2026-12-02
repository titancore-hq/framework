"""Define the application cache repository contract.

The contract is backend-neutral so memory and checkpoint components can use
the same application-facing operations without importing Redis types.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable, Mapping
from datetime import timedelta
from typing import Protocol

from titancore.contracts.support.repository import Repository as BaseRepository

type CacheTtl = int | float | timedelta | None
type CacheCallback = Callable[[], object | Awaitable[object]]


class CacheRepository(BaseRepository[Awaitable[bool]], Protocol):
    """Describe asynchronous cache operations over the repository boundary.

    The shared repository base keeps cache services aligned with configuration
    and environment repositories while this contract supplies async methods.
    """

    async def get(self, key: str, default: object = None) -> object:
        """Retrieve one value or return the supplied default.

        Distinguish an absent key from a stored null value.
        """
        ...

    async def many(self, keys: Iterable[str]) -> dict[str, object]:
        """Retrieve multiple values in one repository operation.

        Include absent keys in the result with a null value.
        """
        ...

    async def put(
        self,
        key: str,
        value: object,
        ttl: CacheTtl = None,
    ) -> bool:
        """Store one value for the requested lifetime.

        A nonpositive TTL removes the key. An omitted TTL stores it
        indefinitely.
        """
        ...

    async def put_many(
        self,
        values: Mapping[str, object],
        ttl: CacheTtl = None,
    ) -> bool:
        """Store multiple values for the requested lifetime.

        Apply one lifetime to all entries in the supplied mapping.
        """
        ...

    async def add(
        self,
        key: str,
        value: object,
        ttl: CacheTtl = None,
    ) -> bool:
        """Store a value only when its key does not already exist.

        An existing entry keeps its value and expiration.
        """
        ...

    async def increment(self, key: str, value: int = 1) -> int:
        """Increment one integer value using the backend's atomic command.

        Create a missing counter from zero and return the updated integer.
        """
        ...

    async def decrement(self, key: str, value: int = 1) -> int:
        """Decrement one integer value using the backend's atomic command.

        Create a missing counter from zero and return the updated integer.
        """
        ...

    async def forever(self, key: str, value: object) -> bool:
        """Store one value without an expiration time.

        The key remains available until deletion or backend eviction.
        """
        ...

    async def forget(self, key: str) -> bool:
        """Remove one value and report whether it existed.

        Return false when the key was already absent.
        """
        ...

    async def flush(self) -> bool:
        """Remove values owned by this repository namespace.

        Limit removal to the namespace owned by this repository.
        """
        ...

    async def pull(self, key: str, default: object = None) -> object:
        """Retrieve one value and remove it from the repository.

        Return the supplied default when the key is absent.
        """
        ...

    async def has(self, key: str) -> bool:
        """Determine whether one key exists.

        An existing key can contain a null value.
        """
        ...

    async def missing(self, key: str) -> bool:
        """Determine whether one key does not exist.

        An existing key with a null value is still present.
        """
        ...

    async def remember(
        self,
        key: str,
        ttl: CacheTtl,
        callback: CacheCallback,
    ) -> object:
        """Retrieve a value or compute and store it for the requested TTL.

        Call the supplied function only on a miss in this operation.
        """
        ...

    async def remember_forever(
        self,
        key: str,
        callback: CacheCallback,
    ) -> object:
        """Retrieve a value or compute and store it indefinitely.

        Compute a missing value without setting an expiration.
        """
        ...

    async def close(self) -> None:
        """Close the backend client owned by the application.

        Each application owns the lifetime of its cache client.
        """
        ...


__all__ = ["CacheCallback", "CacheRepository", "CacheTtl"]
