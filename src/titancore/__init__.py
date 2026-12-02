"""Expose Titancore's minimal application foundation.

The public imports keep application code independent of package internals.
"""

from importlib.metadata import version

from titancore.container import Container
from titancore.facades import DB, App, Cache, Config, Env, Log, Route
from titancore.foundation import (
    Application,
    ApplicationLifecycleError,
    ExceptionHandler,
)
from titancore.logging import Logger, LogManager
from titancore.routing import (
    Router,
    RoutingServiceProvider,
)

__version__ = version("titancore")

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
