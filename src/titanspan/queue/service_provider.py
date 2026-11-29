"""Register a native Taskiq broker for application job submission.

The Taskiq worker owns task execution.
"""

from collections.abc import AsyncIterator

from taskiq_redis import ListQueueBroker

from titanspan.container import Provider, Scope, provide


class QueueProvider(Provider):
    """Manage the application-side lifetime of a native Redis broker.

    The application declares tasks on its configured broker.
    """

    def __init__(self, broker: ListQueueBroker) -> None:
        """Record the configured broker used to submit jobs.

        Args:
            broker: Taskiq Redis broker with application tasks registered.
        """
        super().__init__()
        self._broker = broker

    @provide(scope=Scope.APP)
    async def task_broker(self) -> AsyncIterator[ListQueueBroker]:
        """Start the native broker and close it at application shutdown.

        Yields:
            The native Redis broker for job submission.
        """
        await self._broker.startup()
        try:
            yield self._broker
        finally:
            await self._broker.shutdown()
