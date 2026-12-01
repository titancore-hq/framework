"""Expose the Redis-only application cache boundary.

Redis-py owns connection handling and atomic commands; Titanspan owns the
repository namespace, serialization boundary, and application lifecycle.
"""

from titanspan.cache.exceptions import (
    CacheConfigurationError,
    CacheError,
    CacheSerializationError,
)
from titanspan.cache.repository import Repository
from titanspan.cache.service_provider import CacheServiceProvider

__all__ = [
    "CacheConfigurationError",
    "CacheError",
    "CacheSerializationError",
    "CacheServiceProvider",
    "Repository",
]
