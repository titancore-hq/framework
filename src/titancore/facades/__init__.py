"""Expose application facades.

Provide short access paths to services in the active application.
"""

from titancore.facades.ai import AI
from titancore.facades.app import App
from titancore.facades.artisan import Artisan
from titancore.facades.auth import Auth
from titancore.facades.cache import Cache
from titancore.facades.concurrency import Concurrency
from titancore.facades.config import Config
from titancore.facades.db import DB
from titancore.facades.env import Env
from titancore.facades.event import Event
from titancore.facades.gate import Gate
from titancore.facades.hash import Hash
from titancore.facades.log import Log
from titancore.facades.parallel import Parallel
from titancore.facades.pipeline import Pipeline
from titancore.facades.queue import Queue
from titancore.facades.route import Route
from titancore.facades.schema import Schema
from titancore.facades.storage import Storage
from titancore.facades.validator import Validator

__all__ = [
    "AI",
    "DB",
    "App",
    "Artisan",
    "Auth",
    "Cache",
    "Concurrency",
    "Config",
    "Env",
    "Event",
    "Gate",
    "Hash",
    "Log",
    "Parallel",
    "Pipeline",
    "Queue",
    "Route",
    "Schema",
    "Storage",
    "Validator",
]
