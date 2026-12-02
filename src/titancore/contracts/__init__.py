"""Expose domain contracts over native dependency boundaries.

Import the domain contract for the service being requested.
"""

from titancore.contracts.auth import Authenticatable, Guard, UserProvider
from titancore.contracts.authorization import Ability, Gate
from titancore.contracts.cache import CacheRepository
from titancore.contracts.concurrency import ConcurrencyManager
from titancore.contracts.config import ConfigRepository
from titancore.contracts.container import Container
from titancore.contracts.database import Database, DatabaseSession
from titancore.contracts.filesystem import Filesystem, FilesystemManager
from titancore.contracts.foundation import (
    Application,
    ExceptionHandler,
)
from titancore.contracts.foundation.bootstrapper import Bootstrapper
from titancore.contracts.hashing import Hasher, HashManager
from titancore.contracts.http import Request, UploadedFile
from titancore.contracts.logging import Logger, LogManager
from titancore.contracts.parallel import ParallelManager
from titancore.contracts.routing import Router, RouterGroupContext
from titancore.contracts.support import HtmlRenderable
from titancore.contracts.validation import Factory as ValidationFactory
from titancore.contracts.validation import Validator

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
