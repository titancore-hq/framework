"""Expose authorization services.

Each service retains its owning module boundary.
"""

from titancore.authorization.gate import Gate
from titancore.authorization.middleware import Authorize

__all__ = ["Authorize", "Gate"]
