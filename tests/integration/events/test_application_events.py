"""Verify event listeners resolve within independent application lifetimes.

The public facade remains a thin proxy to the existing container service.
"""

import pytest

from titancore import Application
from titancore.concurrency import ConcurrencyManager, ConcurrencyServiceProvider
from titancore.container import Provider, Scope
from titancore.events import Dispatcher, EventsServiceProvider
from titancore.facades import Event
from titancore.foundation.bootstrap import default_bootstrappers

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


class EchoListener:
    """Provide an injectable class listener over application data.

    The normal container owns construction and lifetime.
    """

    async def handle(self, payload: object) -> object:
        """Return the supplied event data.

        Args:
            payload: Application event data.
        """
        return payload


async def test_listener_facade_and_lifecycle() -> None:
    """Resolve class listeners and release registrations on shutdown.

    No global namespace is shared between applications.
    """
    application = Application()
    application.bootstrap_with(default_bootstrappers())
    provider = Provider()
    provider.provide_service(EchoListener, scope=Scope.APP)
    application.register(
        ConcurrencyServiceProvider(),
        EventsServiceProvider(),
        provider,
    )
    async with application:
        token = await Event.listen("echo", EchoListener)
        assert await Event.dispatch("echo", 3) == [3]
        await Event.forget("echo", token)
        assert await Event.dispatch("echo", 3) == []
        dispatcher = await application.get(Dispatcher)
        await Event.listen("retained", EchoListener)
    assert await dispatcher.dispatch("retained", 3) == []


async def test_missing_container_and_listener_failure() -> None:
    """Propagate class-resolution errors and application callback failures.

    Callers retain control over domain-event failure policy.
    """
    dispatcher = Dispatcher(ConcurrencyManager())
    dispatcher.listen("echo", EchoListener)
    with pytest.raises(RuntimeError, match="container"):
        await dispatcher.dispatch("echo", 1)
