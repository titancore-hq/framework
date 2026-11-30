"""Verify canonical application identity and execution-scope bindings.

Context changes must remain local to each task and restore on scope exit.
"""

from asyncio import CancelledError, Event, create_task, gather, sleep

import pytest

from titanspan._application_context import active_application_context
from titanspan.container.injection import current_scope
from titanspan.foundation import Application

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


@pytest.mark.anyio
async def test_nested_scope_restores_the_application_binding() -> None:
    """Restore the outer application scope after a nested request scope.

    The current context identifies its app, canonical container, and scope.
    """
    application = Application()

    async with application:
        root = active_application_context()
        assert root is not None
        assert root.application is application
        assert root.container is application
        assert root.scope is current_scope()

        async with application.scope() as request_scope:
            request = active_application_context()
            assert request is not None
            assert request.application is application
            assert request.container is application
            assert request.scope is request_scope
            assert current_scope() is request_scope

        assert active_application_context() is root
        assert current_scope() is root.scope

    assert active_application_context() is None


@pytest.mark.anyio
async def test_concurrent_applications_keep_independent_contexts() -> None:
    """Keep application identity isolated across concurrent lifecycles.

    Each task observes only the application whose context it entered.
    """
    left = Application()
    right = Application()

    async def active_application(
        application: Application,
    ) -> object:
        """Return the application bound while its host is active.

        Args:
            application: Application entered by this task.

        Returns:
            The application identity read from the canonical context.
        """
        async with application:
            await sleep(0)
            active = active_application_context()
            assert active is not None
            assert active.container is application
            return active.application

    left_result, right_result = await gather(
        active_application(left), active_application(right)
    )

    assert left_result is left
    assert right_result is right


@pytest.mark.anyio
async def test_nested_applications_restore_the_previous_identity() -> None:
    """Restore the outer app when a nested app context exits.

    Independent applications never replace the canonical container globally.
    """
    left = Application()
    right = Application()

    async with left:
        left_context = active_application_context()
        assert left_context is not None
        assert left_context.application is left

        async with right:
            right_context = active_application_context()
            assert right_context is not None
            assert right_context.application is right
            assert right_context.container is right

        assert active_application_context() is left_context
        assert current_scope() is left_context.scope


@pytest.mark.anyio
async def test_cancelled_child_scope_restores_parent_context() -> None:
    """Restore the parent task binding after cancellation of a child scope.

    The cancelled child must leave its request scope before the parent exits.
    """
    application = Application()
    entered_scope = Event()

    async with application:
        root = active_application_context()
        assert root is not None

        async def wait_in_scope() -> None:
            """Hold a child execution scope until the task is cancelled.

            Cancellation exercises both context token restoration and scope
            cleanup.
            """
            async with application.scope():
                entered_scope.set()
                await Event().wait()

        task = create_task(wait_in_scope())
        await entered_scope.wait()
        task.cancel()
        with pytest.raises(CancelledError):
            await task

        assert active_application_context() is root
        assert current_scope() is root.scope

    assert active_application_context() is None
