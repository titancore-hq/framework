"""Adapt application-owned Cashews stores to a bounded cache facade.

Only the framework cache key space is removed by clearing.
"""

from collections.abc import Awaitable, Callable
from typing import cast

from cashews import Cache as NativeCache
from pydantic import JsonValue

_PREFIX = "titanspan:cache:"


class CacheStore:
    """Expose JSON-value operations on a native cache.

    Cashews owns expiration, eviction, and serialization.
    """

    def __init__(self, native: NativeCache) -> None:
        """Record the configured cache.

        Args:
            native: Application-owned Cashews cache.
        """
        self.native = native

    async def put(self, key: str, value: JsonValue, *, ttl: int) -> None:
        """Store a JSON value with a lifetime in seconds.

        The native cache manages expiration.
        """
        await self.native.set(_PREFIX + key, value, expire=ttl)

    async def get(self, key: str) -> JsonValue:
        """Read a cached value.

        Return None when the key is missing or expired.
        """
        return cast("JsonValue", await self.native.get(_PREFIX + key))

    async def has(self, key: str) -> bool:
        """Check whether the key exists.

        The native cache accounts for expiration.
        """
        return await self.native.exists(_PREFIX + key)

    async def forget(self, key: str) -> bool:
        """Delete one cached key.

        Return True when a value was removed.
        """
        return await self.native.delete(_PREFIX + key)

    async def remember(
        self,
        key: str,
        *,
        ttl: int,
        callback: Callable[[], Awaitable[JsonValue]],
    ) -> JsonValue:
        """Read a cached value or call an async loader.

        Cashews stores the loaded value with the supplied lifetime.
        """
        return cast(
            "JsonValue",
            # Cashews leaves its generic callback return type unbound.
            await self.native.get_or_set(  # pyright: ignore
                _PREFIX + key,
                callback,
                expire=ttl,
            ),
        )

    async def clear(self) -> None:
        """Delete keys in the framework cache namespace.

        Native scan and deletion avoid clearing the entire Redis database.
        """
        await self.native.delete_match(_PREFIX + "*")


class CacheStores:
    """Select the default or explicit process-local store.

    The provider manages native client lifetimes.
    """

    def __init__(self, default: CacheStore, memory: CacheStore) -> None:
        """Record the two supported cache selections.

        Args:
            default: Redis when configured, otherwise the local store.
            memory: Bounded process-local store.
        """
        self.default = default
        self.memory = memory
