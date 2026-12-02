"""Expose the framework-shaped application container boundary.

Application code registers providers through this package without importing
the delegated resolver directly.
"""

from titancore.container.container import Container
from titancore.container.provider import Provider, Scope, provide

__all__ = [
    "Container",
    "Provider",
    "Scope",
    "provide",
]
