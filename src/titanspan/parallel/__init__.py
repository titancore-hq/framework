"""Expose application parallel services.

Python owns the underlying concurrency primitives.
"""

from titanspan.parallel.manager import ParallelManager
from titanspan.parallel.service_provider import ParallelServiceProvider

__all__ = ["ParallelManager", "ParallelServiceProvider"]
