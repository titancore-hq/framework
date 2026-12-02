"""Expose application parallel services.

Python owns the underlying concurrency primitives.
"""

from titancore.parallel.manager import ParallelManager
from titancore.parallel.service_provider import ParallelServiceProvider

__all__ = ["ParallelManager", "ParallelServiceProvider"]
