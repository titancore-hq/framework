"""Compose durable queues through canonical application services.

Application job classes are registered through the existing container.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterable
from typing import cast

from titancore.config import Repository  # noqa: TC001
from titancore.container import Provider, Scope, provide

# The delegated factory resolver evaluates these parameter annotations.
from titancore.contracts.concurrency import (
    ConcurrencyManager,  # noqa: TC001
)
from titancore.contracts.container import Container  # noqa: TC001
from titancore.contracts.queue import QueueManager as QueueManagerContract
from titancore.contracts.queue.job import Job  # noqa: TC001
from titancore.queue.manager import QueueManager


class QueueServiceProvider(Provider):
    """Register native delivery and application job constructors.

    Explicit registration prevents message-controlled class importing.
    """

    def __init__(self) -> None:
        """Declare the application queue manager.

        Applications declare worker-resolvable job classes through the
        ``queue.jobs`` configuration value and register each job class as
        a service through their own providers. Explicit registration
        prevents message-controlled class importing.
        """
        super().__init__()
        self.alias_service(QueueManager, QueueManagerContract)
        self.alias_service(QueueManager, "queue")

    @provide(scope=Scope.APP)
    async def provide_queue(
        self,
        config: Repository,
        container: Container,
        concurrency: ConcurrencyManager,
    ) -> AsyncIterator[QueueManager]:
        """Yield a queue with application-owned resource cleanup.

        Args:
            config: Bootstrapped queue settings.
            container: Canonical dependency resolver.
            concurrency: Existing execution adapter.

        Yields:
            Configured durable queue manager.
        """
        manager = QueueManager(
            config, container, concurrency, _declared_jobs(config)
        )
        try:
            await manager.start()
            yield manager
        finally:
            await manager.close()


def _declared_jobs(config: Repository) -> tuple[type[Job], ...]:
    """Read declared job classes from application configuration.

    Args:
        config: Bootstrapped application configuration repository.

    Returns:
        The declared job classes in declaration order.
    """
    return _job_classes(config.get("queue.jobs", ()))


def _job_classes(values: object) -> tuple[type[Job], ...]:
    """Validate configured queue job declarations.

    Args:
        values: Raw ``queue.jobs`` configuration value.

    Returns:
        The validated job classes in declaration order.

    Raises:
        TypeError: If the value is not an iterable of job classes.
    """
    if isinstance(values, (str, bytes)) or not isinstance(values, Iterable):
        message = "queue jobs must be declared as job classes."
        raise TypeError(message)
    jobs: list[type[Job]] = []
    for value in cast("Iterable[object]", values):
        if not isinstance(value, type):
            message = "queue jobs must be declared as job classes."
            raise TypeError(message)
        jobs.append(cast("type[Job]", value))
    return tuple(jobs)


__all__ = ["QueueServiceProvider"]
