"""Expose domain contracts over native dependency boundaries.

Import the domain contract for the service being requested.
"""

from titanspan.contracts.auth import Authenticatable, Guard, UserProvider
from titanspan.contracts.authorization import Ability, Gate
from titanspan.contracts.cache import CacheRepository
from titanspan.contracts.concurrency import ConcurrencyManager
from titanspan.contracts.config import ConfigRepository
from titanspan.contracts.container import Container
from titanspan.contracts.database import Database, DatabaseSession
from titanspan.contracts.filesystem import Filesystem, FilesystemManager
from titanspan.contracts.foundation import (
    Application,
    ExceptionHandler,
)
from titanspan.contracts.foundation.bootstrapper import Bootstrapper
from titanspan.contracts.hashing import Hasher, HashManager
from titanspan.contracts.http import Request, UploadedFile
from titanspan.contracts.logging import Logger, LogManager
from titanspan.contracts.parallel import ParallelManager
from titanspan.contracts.routing import Router, RouterGroupContext
from titanspan.contracts.support import HtmlRenderable
from titanspan.contracts.validation import Factory as ValidationFactory
from titanspan.contracts.validation import Validator

__all__ = [
    "Ability",
    "Application",
    "Authenticatable",
    "Bootstrapper",
    "CacheRepository",
    "ConcurrencyManager",
    "ConfigRepository",
    "Container",
    "Database",
    "DatabaseSession",
    "ExceptionHandler",
    "Filesystem",
    "FilesystemManager",
    "Gate",
    "Guard",
    "HashManager",
    "Hasher",
    "HtmlRenderable",
    "LogManager",
    "Logger",
    "ParallelManager",
    "Request",
    "Router",
    "RouterGroupContext",
    "UploadedFile",
    "UserProvider",
    "ValidationFactory",
    "Validator",
]
