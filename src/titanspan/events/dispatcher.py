"""Dispatch typed application events through native Blinker signals.

The namespace belongs to one application.
"""

from collections.abc import Awaitable, Callable
from typing import cast

from blinker import Namespace, Signal


class EventDispatcher:
    """Create application-owned signals for Python event classes.

    Blinker retains receivers and performs asynchronous dispatch.
    """

    def __init__(self) -> None:
        """Create a private native signal namespace.

        Each application has an independent namespace.
        """
        self.native = Namespace()

    def _signal(self, kind: type) -> Signal:
        """Select the signal for a module-level event class.

        Use the qualified class name for the native namespace key.
        """
        return self.native.signal(f"{kind.__module__}.{kind.__qualname__}")

    def listen[T](
        self, kind: type[T], listener: Callable[[T], Awaitable[None]]
    ) -> None:
        """Connect a typed asynchronous receiver.

        The application owns the receiver until shutdown.
        """
        self._signal(kind).connect(
            cast("Callable[..., object]", listener), weak=False
        )

    async def dispatch(self, event: object) -> None:
        """Deliver an event through Blinker.

        Receiver order is unspecified. Exceptions propagate to the sender.
        """
        # Blinker accepts coroutine functions at this boundary.
        await self._signal(type(event)).send_async(event)
