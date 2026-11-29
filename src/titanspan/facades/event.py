"""Dispatch application events through the active container.

Blinker owns signal registration and delivery.
"""

from collections.abc import Awaitable, Callable

from titanspan.container.injection import current_scope
from titanspan.events import EventDispatcher


class Event:
    """Access events in the current application.

    Signal subscriptions remain application-scoped.
    """

    @staticmethod
    def listen[T](
        kind: type[T], listener: Callable[[T], Awaitable[None]]
    ) -> None:
        """Register an asynchronous listener for an event class.

        Register it while the application context is active.
        """
        current_scope().native.get_sync(EventDispatcher).listen(kind, listener)

    @staticmethod
    async def dispatch(event: object) -> None:
        """Send a typed event to registered listeners.

        Native Blinker dispatch propagates listener failures.
        """
        await current_scope().native.get_sync(EventDispatcher).dispatch(event)
