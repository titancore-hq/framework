"""Define the application cache repository contract.

The contract is backend-neutral so memory and checkpoint components can use
the same application-facing operations without importing Redis types.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable, Mapping
from datetime import timedelta
from typing import Protocol

from titanspan.contracts.support.repository import Repository

type CacheTtl = int | float | timedelta | None
type CacheCallback = Callable[[], object | Awaitable[object]]


class CacheRepository(Repository, Protocol):
    """Describe asynchronous cache operations over the repository boundary.

    The shared repository base keeps cache services aligned with configuration
    and environment repositories while this contract supplies async methods.
    """

    async def get(self, key: str, default: object = None) -> object:
        """Retrieve one value or return the supplied default.

        This boundary is documented in the owning module.
        """
        ...

    async def many(self, keys: Iterable[str]) -> dict[str, object]:
        """Retrieve multiple values in one repository operation.

        This boundary is documented in the owning module.
        """
        ...

    async def put(
        self,
        key: str,
        value: object,
        ttl: CacheTtl = None,
    ) -> bool:
        """Store one value for the requested lifetime.

        This boundary is documented in the owning module.
        """
        ...

    async def put_many(
        self,
        values: Mapping[str, object],
        ttl: CacheTtl = None,
    ) -> bool:
        """Store multiple values for the requested lifetime.

        This boundary is documented in the owning module.
        """
        ...

    async def add(
        self,
        key: str,
        value: object,
        ttl: CacheTtl = None,
    ) -> bool:
        """Store a value only when its key does not already exist.

        This boundary is documented in the owning module.
        """
        ...

    async def increment(self, key: str, value: int = 1) -> int:
        """Increment one integer value using the backend's atomic command.

        This boundary is documented in the owning module.
        """
        ...

    async def decrement(self, key: str, value: int = 1) -> int:
        """Decrement one integer value using the backend's atomic command.

        This boundary is documented in the owning module.
        """
        ...

    async def forever(self, key: str, value: object) -> bool:
        """Store one value without an expiration time.

        This boundary is documented in the owning module.
        """
        ...

    async def forget(self, key: str) -> bool:
        """Remove one value and report whether it existed.

        This boundary is documented in the owning module.
        """
        ...

    async def flush(self) -> bool:
        """Remove values owned by this repository namespace.

        This boundary is documented in the owning module.
        """
        ...

    async def pull(self, key: str, default: object = None) -> object:
        """Retrieve one value and remove it from the repository.

        This boundary is documented in the owning module.
        """
        ...

    async def has(self, key: str) -> bool:
        """Determine whether one key exists.

        This boundary is documented in the owning module.
        """
        ...

    async def missing(self, key: str) -> bool:
        """Determine whether one key does not exist.

        This boundary is documented in the owning module.
        """
        ...

    async def remember(
        self,
        key: str,
        ttl: CacheTtl,
        callback: CacheCallback,
    ) -> object:
        """Retrieve a value or compute and store it for the requested TTL.

        This boundary is documented in the owning module.
        """
        ...

    async def remember_forever(
        self,
        key: str,
        callback: CacheCallback,
    ) -> object:
        """Retrieve a value or compute and store it indefinitely.

        This boundary is documented in the owning module.
        """
        ...

    async def sear(self, key: str, callback: CacheCallback) -> object:
        """Compute and store a value forever when it is not already cached.

        This boundary is documented in the owning module.
        """
        ...

    async def close(self) -> None:
        """Close the backend client owned by the application.

        This boundary is documented in the owning module.
        """
        ...


__all__ = ["CacheCallback", "CacheRepository", "CacheTtl"]
