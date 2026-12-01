"""Expose Titanspan's minimal application foundation.

The public imports keep application code independent of package internals.
"""

from importlib.metadata import version

from titanspan.container import Container
from titanspan.facades import DB, App, Cache, Config, Env, Log, Route
from titanspan.foundation import (
    Application,
    ApplicationLifecycleError,
    ExceptionHandler,
)
from titanspan.logging import Logger, LogManager
from titanspan.routing import (
    Router,
    RoutingServiceProvider,
)

__version__ = version("titanspan")

__all__ = [
    "DB",
    "App",
    "Application",
    "ApplicationLifecycleError",
    "Cache",
    "Config",
    "Container",
    "Env",
    "ExceptionHandler",
    "Log",
    "LogManager",
    "Logger",
    "Route",
    "Router",
    "RoutingServiceProvider",
    "__version__",
]
