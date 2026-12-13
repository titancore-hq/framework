"""Compose application-local event dispatch through existing services.

The container owns listener resolution and dispatcher lifetime.
"""

from __future__ import annotations

# The delegated factory resolver evaluates these parameter annotations.
from collections.abc import AsyncIterator  # noqa: TC003

from titancore.container import Provider, Scope, provide
from titancore.contracts.concurrency import (
    ConcurrencyManager,  # noqa: TC001
)
from titancore.contracts.container import Container  # noqa: TC001
from titancore.contracts.events import Dispatcher as DispatcherContract
from titancore.events.dispatcher import Dispatcher


class EventsServiceProvider(Provider):
    """Register an application-local dispatcher.

    Applications register listener declarations explicitly.
    """

    def __init__(self) -> None:
        """Declare canonical service aliases.

        No module-global event namespace is created.
        """
        super().__init__()
        self.alias_service(Dispatcher, DispatcherContract)
        self.alias_service(Dispatcher, "events")

    @provide(scope=Scope.APP)
    async def provide_dispatcher(
        self, concurrency: ConcurrencyManager, container: Container
    ) -> AsyncIterator[Dispatcher]:
        """Yield an application-owned signal adapter.

        Args:
            concurrency: Existing execution service.
            container: Canonical application resolver.

        Yields:
            Dispatcher whose listeners are released at shutdown.
        """
        dispatcher = Dispatcher(concurrency, container)
        try:
            yield dispatcher
        finally:
            dispatcher.close()


__all__ = ["EventsServiceProvider"]
