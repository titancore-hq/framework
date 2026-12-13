"""Declare explicit application and framework service providers.

Provider instances belong to one application lifecycle.
"""

from titancore.ai.service_provider import AIServiceProvider
from titancore.auth.service_provider import AuthServiceProvider
from titancore.cache.service_provider import CacheServiceProvider
from titancore.concurrency.service_provider import ConcurrencyServiceProvider
from titancore.container import Provider
from titancore.database import DatabaseServiceProvider
from titancore.events.service_provider import EventsServiceProvider
from titancore.filesystem import FilesystemServiceProvider
from titancore.hashing import HashingServiceProvider
from titancore.http.service_provider import HttpServiceProvider
from titancore.parallel.service_provider import ParallelServiceProvider
from titancore.queue.service_provider import QueueServiceProvider
from titancore.validation import ValidationServiceProvider

PROVIDERS: list[type[Provider]] = [
    HttpServiceProvider,
    EventsServiceProvider,
    QueueServiceProvider,
    DatabaseServiceProvider,
    FilesystemServiceProvider,
    HashingServiceProvider,
    ValidationServiceProvider,
    CacheServiceProvider,
    ParallelServiceProvider,
    ConcurrencyServiceProvider,
    AuthServiceProvider,
    AIServiceProvider,
]

__all__ = ["PROVIDERS"]
