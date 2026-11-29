"""Expose Titanspan's minimal application foundation.

The public imports keep application code independent of package internals.
"""

from importlib.metadata import version

from titanspan.config import Settings
from titanspan.foundation import Application, ApplicationLifecycleError

__version__ = version("titanspan")

__all__ = [
    "Application",
    "ApplicationLifecycleError",
    "Settings",
    "__version__",
]
