"""Expose the independent application console kernel.

HTTP composition never loads console declarations.
"""

from titancore.foundation.console.kernel import Kernel

__all__ = ["Kernel"]
