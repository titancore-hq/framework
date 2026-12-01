"""Expose parallel service contracts.

Job declarations remain native Python callables.
"""

from titanspan.contracts.parallel.driver import Driver
from titanspan.contracts.parallel.manager import ParallelManager

__all__ = ["Driver", "ParallelManager"]
