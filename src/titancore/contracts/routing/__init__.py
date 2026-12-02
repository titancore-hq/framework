"""Expose routing contracts separately from their FastAPI adapter.

Concrete route declarations remain in the runtime routing package.
"""

from titancore.contracts.routing.group_context import RouterGroupContext
from titancore.contracts.routing.router import Router

__all__ = ["Router", "RouterGroupContext"]
