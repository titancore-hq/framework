"""Expose concurrency service contracts.

Job declarations remain native Python callables.
"""

from titancore.contracts.concurrency.manager import ConcurrencyManager

__all__ = ["ConcurrencyManager"]
