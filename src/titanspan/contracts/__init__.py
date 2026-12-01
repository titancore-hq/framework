"""Expose domain contracts over native dependency boundaries.

This declaration defines a documented Titanspan boundary.
"""

from titanspan.contracts.cache import CacheRepository
from titanspan.contracts.config import Repository
from titanspan.contracts.container import Container
from titanspan.contracts.database import Database, DatabaseSession
from titanspan.contracts.foundation import (
    Application,
    ApplicationHost,
    ExceptionHandler,
)
from titanspan.contracts.foundation.bootstrapper import Bootstrapper
from titanspan.contracts.logging import Logger, LogManager
from titanspan.contracts.routing import Router, RouterGroupContext
from titanspan.contracts.support import HtmlRenderable

__all__ = [
    "Application",
    "ApplicationHost",
    "Bootstrapper",
    "CacheRepository",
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
