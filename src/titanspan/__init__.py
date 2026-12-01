"""Expose Titanspan's minimal application foundation.

The public imports keep application code independent of package internals.
"""

from importlib.metadata import version

from titanspan.container import Container
from titanspan.facades import Log
from titanspan.foundation import (
    Application,
    ApplicationLifecycleError,
    ExceptionHandler,
)
from titanspan.logging import Logger, LogManager

__version__ = version("titanspan")

__all__ = [
    "Application",
    "ApplicationLifecycleError",
    "Container",
    "ExceptionHandler",
    "Log",
    "LogManager",
    "Logger",
    "__version__",
]
