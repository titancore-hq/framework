"""Expose authorization services.

Each service retains its owning module boundary.
"""

from titancore.authorization.gate import Gate
from titancore.authorization.middleware import Authorize
from titancore.authorization.service_provider import (
    AuthorizationServiceProvider,
)

__all__ = ["AuthorizationServiceProvider", "Authorize", "Gate"]
