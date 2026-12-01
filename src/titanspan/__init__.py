"""Expose Titanspan's minimal application foundation.

The public imports keep application code independent of package internals.
"""

from importlib.metadata import version

from titanspan.container import Container
from titanspan.foundation import Application, ApplicationLifecycleError

__version__ = version("titanspan")

__all__ = [
    "Application",
    "ApplicationLifecycleError",
    "Container",
    "__version__",
]
