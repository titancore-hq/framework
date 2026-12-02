"""Expose the Redis-only application cache boundary.

Redis-py owns connection handling and atomic commands; Titancore owns the
repository namespace, serialization boundary, and application lifecycle.
"""

from titancore.cache.exceptions import (
    CacheConfigurationError,
    CacheError,
    CacheSerializationError,
)
from titancore.cache.repository import Repository
from titancore.cache.service_provider import CacheServiceProvider

__all__ = [
    "CacheConfigurationError",
    "CacheError",
    "CacheSerializationError",
    "CacheServiceProvider",
    "Repository",
]
