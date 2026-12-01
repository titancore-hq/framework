"""Expose the framework-shaped application container boundary.

Application code registers providers through this package without importing
the delegated resolver directly.
"""

from titanspan.container.container import Container
from titanspan.container.provider import Provider, Scope, provide

__all__ = [
    "Container",
    "Provider",
    "Scope",
    "provide",
]
