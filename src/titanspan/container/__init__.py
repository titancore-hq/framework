"""Expose the Laravel-shaped application container.

Application code imports the facade from this package boundary.
"""

from titanspan.container.container import Container

__all__ = ["Container"]
