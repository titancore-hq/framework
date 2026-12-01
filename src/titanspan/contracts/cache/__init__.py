"""Expose cache contracts without importing Redis infrastructure.

Concrete Redis integration remains in ``titanspan.cache``.
"""

from titanspan.contracts.cache.repository import (
    CacheCallback,
    CacheRepository,
    CacheTtl,
)

__all__ = ["CacheCallback", "CacheRepository", "CacheTtl"]
