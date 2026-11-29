"""Resolve configured cache stores through the active application.

Cashews owns cache execution.
"""

from collections.abc import Awaitable, Callable
from typing import Literal

from pydantic import JsonValue

from titanspan.cache.store import CacheStore, CacheStores
from titanspan.facades.app import App


class Cache:
    """Access the configured application cache.

    Select memory explicitly for process-local temporary values.
    """

    @staticmethod
    async def store(
        name: Literal["default", "memory"] = "default",
    ) -> CacheStore:
        """Resolve one of the supported native store selections.

        The provider owns the selected store.
        """
        stores = await App.make(CacheStores)
        return stores.memory if name == "memory" else stores.default

    @staticmethod
    async def put(key: str, value: JsonValue, *, ttl: int) -> None:
        """Write a value with an expiration in seconds.

        Use the default application cache.
        """
        await (await Cache.store()).put(key, value, ttl=ttl)

    @staticmethod
    async def get(key: str) -> JsonValue:
        """Read a cached value.

        Return None for a missing key.
        """
        return await (await Cache.store()).get(key)

    @staticmethod
    async def has(key: str) -> bool:
        """Check for a cached key.

        The backend accounts for expiration.
        """
        return await (await Cache.store()).has(key)

    @staticmethod
    async def forget(key: str) -> bool:
        """Remove a key from the application cache.

        Return True if a key was removed.
        """
        return await (await Cache.store()).forget(key)

    @staticmethod
    async def remember(
        key: str,
        *,
        ttl: int,
        callback: Callable[[], Awaitable[JsonValue]],
    ) -> JsonValue:
        """Load and cache a value on a miss.

        The callback runs asynchronously.
        """
        return await (await Cache.store()).remember(
            key,
            ttl=ttl,
            callback=callback,
        )

    @staticmethod
    async def clear() -> None:
        """Clear the framework cache keys on the default store.

        Other Redis key spaces are outside this operation.
        """
        await (await Cache.store()).clear()
