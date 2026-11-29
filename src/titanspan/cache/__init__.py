"""Expose the cache service provider.

The application registers this provider with Dishka.
"""

from titanspan.cache.service_provider import CacheProvider

__all__ = ["CacheProvider"]
