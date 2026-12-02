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
from redis.exceptions import ResponseError

from titancore.cache.exceptions import (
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
from titancore.contracts.cache import (
    CacheCallback,
    CacheTtl,
)
from titancore.contracts.cache import (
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

    from redis.asyncio.client import Pipeline

_JSON_PREFIX = b"j:"
_BYTES_PREFIX = b"b:"
_DELETE_BATCH_SIZE = 500


class Repository(RepositoryContract):
    """Expose a namespaced cache repository over redis-py.

    Redis stores serialized values under one escaped namespace.
    """

    def __init__(
        self,
        url: str = "redis://localhost:6379/0",
        *,
        prefix: str = "titancore:cache",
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
        # Encode the namespace delimiter to keep nested prefixes independent.
        self._namespace = self._prefix.replace("%", "%25").replace(":", "%3A")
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

        Return the configured prefix before adding key separators.
        """
        return self._prefix

    async def get(self, key: str, default: object = None) -> object:
        """Retrieve one decoded value or return the supplied default.

        Distinguish an absent key from a stored null value.
        """
        raw = await self._read(key)
        if raw is None:
            return default
        return _decode(raw)

    async def many(self, keys: Iterable[str]) -> dict[str, object]:
        """Retrieve multiple decoded values with one Redis ``MGET``.

        Include absent keys in the result with a null value.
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

        A nonpositive TTL removes the key. An omitted TTL stores it
        indefinitely.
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

        Apply one lifetime to all entries in the supplied mapping.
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

        An existing entry keeps its value and expiration.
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

        Create a missing counter from zero and return the updated integer.
        """
        _validate_counter(value)
        self._ensure_open()
        storage_key = self._key(key)
        try:
            return int(await self._redis.incrby(storage_key, value))
        except ResponseError:
            return await self._increment_legacy(storage_key, value)

    async def _increment_legacy(self, key: str, value: int) -> int:
        """Convert tagged integers within a watched Redis transaction.

        Redis retries when another writer changes the key before commit.
        """

        async def queue(pipe: Pipeline) -> None:
            """Queue normalization, when required, before incrementing.

            The watch protects both the value and its expiration.
            """
            raw = cast("bytes | str | None", await pipe.get(key))
            pipe.multi()
            if raw is not None and type(decoded := _decode(raw)) is int:
                pipe.set(key, decoded, keepttl=True)
            pipe.incrby(key, value)

        results = cast(
            "list[object]",
            await self._redis.transaction(queue, key),
        )
        return cast("int", results[-1])

    async def decrement(self, key: str, value: int = 1) -> int:
        """Decrement one integer value using Redis ``INCRBY``.

        Create a missing counter from zero and return the updated integer.
        """
        _validate_counter(value)
        return await self.increment(key, -value)

    async def forever(self, key: str, value: object) -> bool:
        """Store one value without an expiration time.

        The key remains available until deletion or backend eviction.
        """
        return await self.put(key, value)

    async def forget(self, key: str) -> bool:
        """Remove one value and report whether Redis deleted it.

        Return false when the key was already absent.
        """
        self._ensure_open()
        deleted = await self._redis.delete(self._key(key))
        return bool(deleted)

    async def flush(self) -> bool:
        """Delete only keys owned by this repository namespace.

        Limit removal to the namespace owned by this repository.
        """
        self._ensure_open()
        pending: list[str | bytes] = []
        keys = cast(
            "AsyncIterator[str | bytes]",
            self._redis.scan_iter(  # pyright: ignore[reportUnknownMemberType]
                match=_namespace_pattern(self._namespace),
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

        Return the supplied default when the key is absent.
        """
        self._ensure_open()
        raw = await self._redis.getdel(self._key(key))
        return default if raw is None else _decode(raw)

    async def has(self, key: str) -> bool:
        """Determine whether one namespaced key exists.

        An existing key can contain a null value.
        """
        self._ensure_open()
        return bool(await self._redis.exists(self._key(key)))

    async def missing(self, key: str) -> bool:
        """Determine whether one namespaced key does not exist.

        An existing key with a null value is still present.
        """
        return not await self.has(key)

    async def remember(
        self,
        key: str,
        ttl: CacheTtl,
        callback: CacheCallback,
    ) -> object:
        """Retrieve a value or compute and store it for the requested TTL.

        Concurrent misses can each invoke the callback. The final completed
        write determines the cached value.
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

        Compute a missing value without setting an expiration.
        """
        return await self.remember(key, None, callback)

    async def close(self) -> None:
        """Close the Redis client owned by this repository once.

        Each application owns the lifetime of its cache client.
        """
        if self._closed:
            return
        await self._redis.aclose()
        self._closed = True

    def _native_client(self) -> Redis:
        """Borrow the existing Redis client for framework integrations.

        The repository retains ownership of its connection pool.
        """
        self._ensure_open()
        return self._redis

    async def _read(self, key: str) -> bytes | str | None:
        """Read one raw value while preserving Redis's missing result.

        Keep a backend miss distinct from a serialized null value.
        """
        self._ensure_open()
        value = await self._redis.get(self._key(key))
        return cast("bytes | str | None", value)

    def _key(self, key: str) -> str:
        """Build one namespaced Redis key.

        The escaped namespace ends at the first literal colon.
        """
        return f"{self._namespace}:{key}"

    def _ensure_open(self) -> None:
        """Reject operations after application shutdown.

        Redis commands must stop after the repository closes.
        """
        if self._closed:
            raise RuntimeError(CACHE_CLOSED_ERROR)


def _validate_url(url: str) -> None:
    """Validate that the configured URL selects a Redis transport.

    Accept TCP, TLS, and Unix socket connections.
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

    Round positive fractional durations up to the next millisecond.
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

    Reject booleans even though Python treats them as integers.
    """
    if type(value) is bool or type(value) is not int:
        raise TypeError(CACHE_COUNTER_ERROR)


async def _resolve(callback: CacheCallback) -> object:
    """Resolve a synchronous or asynchronous cache callback.

    Await asynchronous callbacks and return synchronous values directly.
    """
    value = callback()
    if inspect.isawaitable(value):
        return await cast("Awaitable[object]", value)
    return value


def _encode(value: object) -> bytes:
    """Encode Python-native JSON values or raw bytes safely.

    Tag bytes and JSON while leaving counters usable by Redis.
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

    Accept tagged payloads and native Redis counter values.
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
