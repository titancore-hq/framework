"""Exercise application events through the native signal backend.

Listeners remain application-owned and failures propagate to callers.
"""

import asyncio

import pytest

from titancore.concurrency import ConcurrencyManager
from titancore.events import Dispatcher

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


async def test_dispatch_and_forget() -> None:
    """Dispatch independent signals and remove a retained listener.

    Native signals own listener storage; no global namespace is used.
    """
    dispatcher = Dispatcher(ConcurrencyManager())
    token = dispatcher.listen("saved", lambda value: value)
    assert await dispatcher.dispatch("saved", {"id": 1}) == [{"id": 1}]
    assert await dispatcher.dispatch("other", 1) == []
    dispatcher.forget("saved", token)
    assert await dispatcher.dispatch("saved", 1) == []


async def test_concurrent_and_failure() -> None:
    """Reuse structured concurrency for opt-in listener execution.

    Exceptions remain visible and namespaces stay independent.
    """
    dispatcher = Dispatcher(ConcurrencyManager())
    dispatcher.listen("saved", lambda value: value)
    assert await dispatcher.dispatch("saved", 2, concurrent=True) == [2]
    assert await Dispatcher(ConcurrencyManager()).dispatch("saved", 2) == []
    dispatcher.close()
    assert await dispatcher.dispatch("saved", 2) == []


async def test_listener_error_cancels_concurrent_sibling() -> None:
    """Retain structured cancellation when a concurrent listener fails.

    Listener cleanup runs before the grouped failure reaches the caller.
    """
    ready = asyncio.Event()
    closed = asyncio.Event()

    async def waiting(_payload: object) -> None:
        """Retain a cleanup obligation while another listener executes.

        Args:
            _payload: Unused application data.
        """
        try:
            ready.set()
            await asyncio.Event().wait()
        finally:
            closed.set()

    async def failing(_payload: object) -> None:
        """Fail after its sibling has entered execution.

        Args:
            _payload: Unused application data.
        """
        await ready.wait()
        raise ValueError

    dispatcher = Dispatcher(ConcurrencyManager())
    dispatcher.listen("work", waiting)
    dispatcher.listen("work", failing)
    with pytest.raises(ExceptionGroup):
        await dispatcher.dispatch("work", concurrent=True)
    assert closed.is_set()
