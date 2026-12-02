"""Proxy events operations to the current application.

The facade owns no execution state or dependency registry.
"""

from collections.abc import Callable

from titancore.contracts.events import Dispatcher, Listener, Receiver
from titancore.facades.app import App


class Event:
    """Resolve the service owned by the current application.

    Resource lifetime remains with its service provider.
    """

    @classmethod
    async def manager(cls) -> Dispatcher:
        """Resolve the current application service.

        Returns:
            Application-owned service contract.
        """
        return await App.get(Dispatcher)

    @classmethod
    async def listen(
        cls, event: str, listener: Callable[[object], object] | type[Listener]
    ) -> Receiver:
        """Register a listener on the current application dispatcher.

        Args:
            event: Literal event name.
            listener: Callback or registered listener class.
        """
        return (await cls.manager()).listen(event, listener)

    @classmethod
    async def forget(cls, event: str, receiver: Receiver | None = None) -> None:
        """Remove current application listeners.

        Args:
            event: Literal event name.
            receiver: Optional single registration token.
        """
        (await cls.manager()).forget(event, receiver)

    @classmethod
    async def dispatch(
        cls, event: str, payload: object = None, *, concurrent: bool = False
    ) -> list[object]:
        """Forward the supplied operation to the application service.

        The concrete adapter retains validation and execution semantics.
        """
        return await (await cls.manager()).dispatch(
            event, payload, concurrent=concurrent
        )


__all__ = ["Event"]
