"""Expose the foundation HTTP kernel.

The kernel owns HTTP host construction and ASGI lifecycle wiring.
"""

from titancore.foundation.http.injection import FromContainer, inject
from titancore.foundation.http.kernel import Kernel

__all__ = ["FromContainer", "Kernel", "inject"]
