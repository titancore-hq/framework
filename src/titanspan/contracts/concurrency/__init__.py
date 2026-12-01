"""Expose concurrency service contracts.

Job declarations remain native Python callables.
"""

from titanspan.contracts.concurrency.manager import ConcurrencyManager

__all__ = ["ConcurrencyManager"]
