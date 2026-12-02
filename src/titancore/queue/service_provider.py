"""Compose durable queues through canonical application services.

Application job classes are registered through the existing container.
"""

from collections.abc import AsyncIterator

from titancore.config import Repository
from titancore.container import Provider, Scope, provide
from titancore.contracts.concurrency import ConcurrencyManager
from titancore.contracts.container import Container
from titancore.contracts.queue import QueueManager as QueueManagerContract
from titancore.contracts.queue.job import Job
from titancore.queue.manager import QueueManager


class QueueServiceProvider(Provider):
    """Register native delivery and application job constructors.

    Explicit registration prevents message-controlled class importing.
    """

    def __init__(self, *jobs: type[Job]) -> None:
        """Declare worker-resolvable application jobs.

        Args:
            jobs: Job classes available in producer and worker applications.
        """
        super().__init__()
        self._jobs = jobs
        for job in jobs:
            self.provide_service(job, scope=Scope.APP)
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
        manager = QueueManager(config, container, concurrency, self._jobs)
        try:
            await manager.start()
            yield manager
        finally:
            await manager.close()


__all__ = ["QueueServiceProvider"]
