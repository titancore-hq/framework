"""Adapt native signals to the framework container and concurrency service.

Each dispatcher owns a private Blinker namespace.
"""

from collections.abc import Callable
from functools import partial
from typing import cast

from blinker import Namespace

from titancore.contracts.concurrency import ConcurrencyManager
from titancore.contracts.container import Container
from titancore.contracts.database import DatabaseSession
from titancore.contracts.events import Dispatcher as DispatcherContract
from titancore.contracts.events import Listener, Receiver
from titancore.contracts.queue import QueueManager
from titancore.contracts.queue.job import Job


class Dispatcher(DispatcherContract):
    """Dispatch literal event names to registered application listeners.

    Sequential delivery stops at the first failure. Native signal receiver
    ordering is unspecified. Concurrent delivery uses structured concurrency.
    """

    def __init__(
        self,
        concurrency: ConcurrencyManager,
        container: Container | None = None,
    ) -> None:
        """Retain framework services without constructing a second resolver.

        Args:
            concurrency: Existing structured concurrency service.
            container: Optional resolver for class listener constructors.
        """
        self._signals = Namespace()
        self._concurrency = concurrency
        self._container = container

    def listen(
        self, event: str, listener: Callable[[object], object] | type[Listener]
    ) -> Receiver:
        """Connect a callable or container-resolved listener class.

        Args:
            event: Literal event name; wildcard matching is not implicit.
            listener: Callback or registered class exposing handle.

        Returns:
            Registration token accepted by forget.
        """

        async def invoke(payload: object) -> object:
            """Resolve and invoke a listener using existing services.

            Args:
                payload: Event data supplied by the dispatcher.

            Returns:
                The listener result.
            """
            callback = listener
            if isinstance(listener, type):
                if self._container is None:
                    message = (
                        "Class listeners require an application container."
                    )
                    raise RuntimeError(message)
                resolved = cast("Listener", await self._container.get(listener))
                callback = resolved.handle
            return (await self._concurrency.run([partial(callback, payload)]))[
                0
            ]

        self._signals.signal(event).connect(invoke, weak=False)
        return invoke

    def forget(self, event: str, receiver: Receiver | None = None) -> None:
        """Disconnect one registration or all listeners for an event.

        Args:
            event: Literal event name.
            receiver: Registration token, or None for all receivers.
        """
        signal = self._signals.signal(event)
        selected = (
            [receiver]
            if receiver is not None
            else list(signal.receivers_for(None))
        )
        for callback in selected:
            signal.disconnect(callback)

    async def dispatch(
        self, event: str, payload: object = None, *, concurrent: bool = False
    ) -> list[object]:
        """Deliver an event and retain native failure semantics.

        Args:
            event: Literal event name.
            payload: Application-owned data.
            concurrent: Enable independent structured listener execution.

        Returns:
            Listener results in native receiver order.
        """
        signal = self._signals.signal(event)
        if concurrent:
            callbacks = cast("list[Receiver]", list(signal.receivers_for(None)))
            return await self._concurrency.run(
                [partial(callback, payload) for callback in callbacks]
            )
        results = await signal.send_async(payload)
        return [result for _callback, result in results]

    def dispatch_after_commit(
        self, session: DatabaseSession, event: str, payload: object = None
    ) -> None:
        """Defer event publication until a database unit of work commits.

        Args:
            session: Owning database transaction.
            event: Literal event name.
            payload: Application event data.
        """
        session.after_commit(partial(self.dispatch, event, payload))

    def listen_queued(
        self, event: str, job: type[Job], queue: QueueManager
    ) -> Receiver:
        """Publish an application job when an event is dispatched.

        Args:
            event: Literal event name.
            job: Registered job handling event and payload fields.
            queue: Application-owned durable dispatch service.

        Returns:
            Registration token for explicit removal.
        """

        async def enqueue(payload: object) -> object:
            """Publish JSON event data through the queue contract.

            Args:
                payload: JSON-compatible event data.

            Returns:
                Opaque queued job identifier.
            """
            return (
                await queue.dispatch(job, {"event": event, "payload": payload})
            ).id

        return self.listen(event, enqueue)

    def close(self) -> None:
        """Disconnect retained listeners when the application closes.

        The dispatcher owns no threads or transport resources.
        """
        for event in list(self._signals):
            self.forget(event)


__all__ = ["Dispatcher"]
