"""Expose the foundation HTTP kernel.

The kernel owns HTTP host construction and ASGI lifecycle wiring.
"""

from titanspan.foundation.http.injection import FromContainer, inject
from titanspan.foundation.http.kernel import Kernel

__all__ = ["FromContainer", "Kernel", "inject"]
