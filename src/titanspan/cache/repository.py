"""Provide the Redis-backed application cache repository.

Redis owns storage and atomic counters while this adapter owns namespaces,
safe JSON serialization, and the framework-shaped repository API.
"""

from __future__ import annotations

import base64
import inspect
import json
import math
from datetime import timedelta
from typing import TYPE_CHECKING, cast
from urllib.parse import urlparse

from redis.asyncio import Redis

from titanspan.cache.exceptions import (
    CACHE_CLOSED_ERROR,
    CACHE_COUNTER_ERROR,
    CACHE_FORMAT_ERROR,
    CACHE_REQUIRES_PREFIX_ERROR,
    CACHE_REQUIRES_REDIS_ERROR,
    CACHE_TTL_ERROR,
    CACHE_VALUE_ERROR,
    CacheConfigurationError,
    CacheSerializationError,
)
from titanspan.contracts.cache import (
    CacheCallback,
    CacheTtl,
)
from titanspan.contracts.cache import (
    CacheRepository as RepositoryContract,
)

if TYPE_CHECKING:
    from collections.abc import (
        AsyncIterator,
        Awaitable,
        Callable,
        Iterable,
        Mapping,
    )

_JSON_PREFIX = b"j:"
_BYTES_PREFIX = b"b:"
_DELETE_BATCH_SIZE = 500


class Repository(RepositoryContract):
    """Expose a namespaced cache repository over redis-py.

    This boundary is documented in the owning module.
    """

    def __init__(
        self,
        url: str = "redis://localhost:6379/0",
        *,
        prefix: str = "titanspan:cache",
        client: Redis | None = None,
    ) -> None:
        """Create a lazy Redis repository.

        Args:
            url: Redis, TLS Redis, or Unix-socket Redis connection URL.
            prefix: Namespace used by every key and flush operation.
            client: Optional redis-py client supplied by an integration owner.

        Raises:
            CacheConfigurationError: If the URL or namespace is unsupported.
        """
        _validate_url(url)
        if not prefix.strip(":"):
            raise CacheConfigurationError(CACHE_REQUIRES_PREFIX_ERROR)

        self._prefix = prefix.rstrip(":")
        redis_from_url = cast(
            "Callable[..., Redis]",
            Redis.from_url,  # pyright: ignore[reportUnknownMemberType]
        )
        self._redis = client or redis_from_url(
            url,
            decode_responses=False,
        )
        self._closed = False

    @property
    def prefix(self) -> str:
        """Return the namespace used by this repository.

        This boundary is documented in the owning module.
        """
        return self._prefix

    async def get(self, key: str, default: object = None) -> object:
        """Retrieve one decoded value or return the supplied default.

        This boundary is documented in the owning module.
        """
        raw = await self._read(key)
        if raw is None:
            return default
        return _decode(raw)

    async def many(self, keys: Iterable[str]) -> dict[str, object]:
        """Retrieve multiple decoded values with one Redis ``MGET``.

        This boundary is documented in the owning module.
        """
        requested = list(keys)
        if not requested:
            return {}

        self._ensure_open()
        values = await self._redis.mget(
            [self._key(key) for key in requested],
        )
        return {
            key: None if value is None else _decode(value)
            for key, value in zip(requested, values, strict=True)
        }

    async def put(
        self,
        key: str,
        value: object,
        ttl: CacheTtl = None,
    ) -> bool:
        """Store one safely encoded value for the requested TTL.

        This boundary is documented in the owning module.
        """
        self._ensure_open()
        encoded = _encode(value)
        milliseconds = _ttl_milliseconds(ttl)
        if milliseconds == 0:
            await self._redis.delete(self._key(key))
            return True

        if milliseconds is None:
            result = await self._redis.set(self._key(key), encoded)
        else:
            result = await self._redis.set(
                self._key(key),
                encoded,
                px=milliseconds,
            )
        return bool(result)

    async def put_many(
        self,
        values: Mapping[str, object],
        ttl: CacheTtl = None,
    ) -> bool:
        """Store multiple values through the repository's ``put`` API.

        This boundary is documented in the owning module.
        """
        for key, value in values.items():
            await self.put(key, value, ttl)
        return True

    async def add(
        self,
        key: str,
        value: object,
        ttl: CacheTtl = None,
    ) -> bool:
        """Store a value only when the namespaced key does not exist.

        This boundary is documented in the owning module.
        """
        self._ensure_open()
        milliseconds = _ttl_milliseconds(ttl)
        if milliseconds == 0:
            return False

        if milliseconds is not None:
            result = await self._redis.set(
                self._key(key),
                _encode(value),
                nx=True,
                px=milliseconds,
            )
        else:
            result = await self._redis.set(
                self._key(key),
                _encode(value),
                nx=True,
            )
        return bool(result)

    async def increment(self, key: str, value: int = 1) -> int:
        """Increment one integer value using Redis ``INCRBY``.

        This boundary is documented in the owning module.
        """
        _validate_counter(value)
        self._ensure_open()
        result = await self._redis.incrby(self._key(key), value)
        return int(result)

    async def decrement(self, key: str, value: int = 1) -> int:
        """Decrement one integer value using Redis ``INCRBY``.

        This boundary is documented in the owning module.
        """
        _validate_counter(value)
        return await self.increment(key, -value)

    async def forever(self, key: str, value: object) -> bool:
        """Store one value without an expiration time.

        This boundary is documented in the owning module.
        """
        return await self.put(key, value)

    async def forget(self, key: str) -> bool:
        """Remove one value and report whether Redis deleted it.

        This boundary is documented in the owning module.
        """
        self._ensure_open()
        deleted = await self._redis.delete(self._key(key))
        return bool(deleted)

    async def flush(self) -> bool:
        """Delete only keys owned by this repository namespace.

        This boundary is documented in the owning module.
        """
        self._ensure_open()
        pending: list[str | bytes] = []
        keys = cast(
            "AsyncIterator[str | bytes]",
            self._redis.scan_iter(  # pyright: ignore[reportUnknownMemberType]
                match=_namespace_pattern(self._prefix),
            ),
        )
        async for key in keys:
            pending.append(key)
            if len(pending) >= _DELETE_BATCH_SIZE:
                await self._redis.delete(*pending)
                pending.clear()

        if pending:
            await self._redis.delete(*pending)
        return True

    async def pull(self, key: str, default: object = None) -> object:
        """Retrieve one decoded value and delete it.

        This boundary is documented in the owning module.
        """
        self._ensure_open()
        raw = await self._redis.getdel(self._key(key))
        return default if raw is None else _decode(raw)

    async def has(self, key: str) -> bool:
        """Determine whether one namespaced key exists.

        This boundary is documented in the owning module.
        """
        self._ensure_open()
        return bool(await self._redis.exists(self._key(key)))

    async def missing(self, key: str) -> bool:
        """Determine whether one namespaced key does not exist.

        This boundary is documented in the owning module.
        """
        return not await self.has(key)

    async def remember(
        self,
        key: str,
        ttl: CacheTtl,
        callback: CacheCallback,
    ) -> object:
        """Retrieve a value or compute and store it for the requested TTL.

        This boundary is documented in the owning module.
        """
        raw = await self._read(key)
        if raw is not None:
            return _decode(raw)

        value = await _resolve(callback)
        await self.put(key, value, ttl)
        return value

    async def remember_forever(
        self,
        key: str,
        callback: CacheCallback,
    ) -> object:
        """Retrieve a value or compute and store it indefinitely.

        This boundary is documented in the owning module.
        """
        return await self.remember(key, None, callback)

    async def sear(self, key: str, callback: CacheCallback) -> object:
        """Provide framework's forever-remember alias.

        This boundary is documented in the owning module.
        """
        return await self.remember_forever(key, callback)

    async def close(self) -> None:
        """Close the Redis client owned by this repository once.

        This boundary is documented in the owning module.
        """
        if self._closed:
            return
        await self._redis.aclose()
        self._closed = True

    async def _read(self, key: str) -> bytes | str | None:
        """Read one raw value while preserving Redis's missing result.

        This boundary is documented in the owning module.
        """
        self._ensure_open()
        value = await self._redis.get(self._key(key))
        return cast("bytes | str | None", value)

    def _key(self, key: str) -> str:
        """Build one namespaced Redis key.

        This boundary is documented in the owning module.
        """
        return f"{self._prefix}:{key}"

    def _ensure_open(self) -> None:
        """Reject operations after application shutdown.

        This boundary is documented in the owning module.
        """
        if self._closed:
            raise RuntimeError(CACHE_CLOSED_ERROR)


def _validate_url(url: str) -> None:
    """Validate that the configured URL selects a Redis transport.

    This boundary is documented in the owning module.
    """
    scheme = urlparse(url).scheme.lower()
    if scheme not in {"redis", "rediss", "unix"}:
        raise CacheConfigurationError(CACHE_REQUIRES_REDIS_ERROR)


def _namespace_pattern(prefix: str) -> str:
    """Build a Redis glob with a literal namespace prefix.

    Only the final wildcard may match arbitrary key characters.
    """
    literal = "".join(
        f"\\{character}" if character in "\\*?[]" else character
        for character in prefix
    )
    return f"{literal}:*"


def _ttl_milliseconds(ttl: CacheTtl) -> int | None:
    """Convert supported TTL values into Redis milliseconds.

    This boundary is documented in the owning module.
    """
    if ttl is None:
        return None
    if type(ttl) is bool:
        raise TypeError(CACHE_TTL_ERROR)
    if isinstance(ttl, timedelta):
        seconds = ttl.total_seconds()
    else:
        try:
            seconds = float(ttl)
        except (TypeError, ValueError) as error:
            raise TypeError(CACHE_TTL_ERROR) from error

    if seconds <= 0:
        return 0
    return max(1, math.ceil(seconds * 1000))


def _validate_counter(value: int) -> None:
    """Require Redis counter increments to be integer values.

    This boundary is documented in the owning module.
    """
    if type(value) is bool or type(value) is not int:
        raise TypeError(CACHE_COUNTER_ERROR)


async def _resolve(callback: CacheCallback) -> object:
    """Resolve a synchronous or asynchronous cache callback.

    This boundary is documented in the owning module.
    """
    value = callback()
    if inspect.isawaitable(value):
        return await cast("Awaitable[object]", value)
    return value


def _encode(value: object) -> bytes:
    """Encode Python-native JSON values or raw bytes safely.

    This boundary is documented in the owning module.
    """
    if type(value) is int:
        return str(value).encode("ascii")
    if isinstance(value, bytes):
        return _BYTES_PREFIX + base64.b64encode(value)
    try:
        payload = json.dumps(
            value,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
        )
    except (TypeError, ValueError) as error:
        raise CacheSerializationError(CACHE_VALUE_ERROR) from error
    return _JSON_PREFIX + payload.encode("utf-8")


def _decode(value: bytes | str) -> object:
    """Decode one safe JSON or raw-bytes cache value.

    This boundary is documented in the owning module.
    """
    raw = value.encode("utf-8") if isinstance(value, str) else value
    try:
        if raw.startswith(_BYTES_PREFIX):
            return base64.b64decode(raw[2:], validate=True)
        payload = raw[2:] if raw.startswith(_JSON_PREFIX) else raw
        return json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as error:
        raise CacheSerializationError(CACHE_FORMAT_ERROR) from error


__all__ = ["Repository"]
