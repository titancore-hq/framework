"""Expose cache contracts without importing Redis infrastructure.

Concrete Redis integration remains in ``titancore.cache``.
"""

from titancore.contracts.cache.repository import (
    CacheCallback,
    CacheRepository,
    CacheTtl,
)

__all__ = ["CacheCallback", "CacheRepository", "CacheTtl"]
