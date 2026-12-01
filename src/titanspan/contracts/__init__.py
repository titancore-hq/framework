"""Expose domain contracts over native dependency boundaries.

This declaration defines a documented Titanspan boundary.
"""

from titanspan.contracts.bootstrapper import Bootstrapper
from titanspan.contracts.container import Container
from titanspan.contracts.database import Database, DatabaseSession
from titanspan.contracts.foundation import (
    Application,
    ApplicationHost,
    ExceptionHandler,
)
from titanspan.contracts.logging import Logger, LogManager
from titanspan.contracts.routing import Router, RouterGroupContext
from titanspan.contracts.support import HtmlRenderable, Repository

__all__ = [
    "Application",
    "ApplicationHost",
    "Bootstrapper",
    "Container",
    "Database",
    "DatabaseSession",
    "ExceptionHandler",
    "HtmlRenderable",
    "LogManager",
    "Logger",
    "Repository",
    "Router",
    "RouterGroupContext",
]
