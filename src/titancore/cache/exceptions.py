"""Define cache-specific validation and serialization errors.

Redis client errors remain visible to callers because connection failures are
operational failures rather than cache value errors.
"""


class CacheError(RuntimeError):
    """Describe a failure in the framework cache boundary.

    Callers can catch this base class for errors defined by Titancore.
    """


class CacheConfigurationError(CacheError, ValueError):
    """Describe an unsupported Redis URL or invalid cache namespace.

    The repository raises this before issuing any Redis commands.
    """


class CacheSerializationError(CacheError, ValueError):
    """Describe a value that cannot use the safe cache serialization format.

    The cache codec raises this for unsupported or unreadable values.
    """


CACHE_CLOSED_ERROR = "The cache repository has been closed."
CACHE_REQUIRES_REDIS_ERROR = "Cache requires a Redis URL."
CACHE_REQUIRES_PREFIX_ERROR = "Cache requires a non-empty Redis key prefix."
CACHE_TTL_ERROR = "Cache TTL must be seconds, timedelta, or None."
CACHE_COUNTER_ERROR = "Cache counters require integer values."
CACHE_VALUE_ERROR = "Cache values must be JSON-compatible or bytes."
CACHE_FORMAT_ERROR = (
    "Redis contains a value outside the cache serialization format."
)


__all__ = [
    "CACHE_CLOSED_ERROR",
    "CACHE_COUNTER_ERROR",
    "CACHE_FORMAT_ERROR",
    "CACHE_REQUIRES_PREFIX_ERROR",
    "CACHE_REQUIRES_REDIS_ERROR",
    "CACHE_TTL_ERROR",
    "CACHE_VALUE_ERROR",
    "CacheConfigurationError",
    "CacheError",
    "CacheSerializationError",
]
