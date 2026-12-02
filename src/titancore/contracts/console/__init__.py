"""Expose the console lifecycle contract.

Implementations retain their native parser boundary.
"""

from titancore.contracts.console.kernel import Kernel

__all__ = ["Kernel"]
