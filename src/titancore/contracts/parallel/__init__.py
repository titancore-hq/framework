"""Expose parallel service contracts.

Job declarations remain native Python callables.
"""

from titancore.contracts.parallel.driver import Driver
from titancore.contracts.parallel.manager import ParallelManager

__all__ = ["Driver", "ParallelManager"]
