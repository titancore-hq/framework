"""Describe application-local event dispatch.

Durable delivery belongs to the queue boundary.
"""

from collections.abc import Awaitable, Callable
from typing import Protocol

from titancore.contracts.events.listener import Listener

type Receiver = Callable[[object], Awaitable[object]]


class Dispatcher(Protocol):
    """Expose async event delivery without a global signal namespace.

    Native listener failures propagate to the caller.
    """

    def listen(
        self, event: str, listener: Callable[[object], object] | type[Listener]
    ) -> Receiver:
        """Register an application callable or container-resolved class.

        Args:
            event: Literal event name.
            listener: Callback or listener class.
        """
        ...

    def forget(self, event: str, receiver: Receiver | None = None) -> None:
        """Remove one registration or all listeners for an event.

        Args:
            event: Literal event name.
            receiver: Optional registration token.
        """
        ...

    async def dispatch(
        self, event: str, payload: object = None, *, concurrent: bool = False
    ) -> list[object]:
        """Deliver one event to the current application's listeners.

        Args:
            event: Literal event name.
            payload: Application-owned data.
            concurrent: Whether listeners may execute concurrently.
        """
        ...


__all__ = ["Dispatcher", "Receiver"]
