"""Verify Titancore's small application bootstrap against the container.

These tests cover dependency resolution and resource
cleanup through the installed dependency engine.
"""

import pytest
from tests.integration.foundation.managed_resource import ManagedResource
from tests.integration.foundation.resource_provider import ResourceProvider

from titancore import Application
from titancore.foundation import ApplicationLifecycleError


@pytest.mark.integration
@pytest.mark.anyio
async def test_application_closes_container_resources() -> None:
    """Delegate provider resolution and cleanup to the resolver.

    The resource remains open during use and closes at application exit.
    """
    application = Application()
    application.register(ResourceProvider())

    async with application:
        resource = await application.services.get(ManagedResource)
        assert not resource.closed

    assert resource.closed


@pytest.mark.integration
def test_services_are_unavailable_before_startup() -> None:
    """Require startup before exposing the dependency container.

    This prevents resolution against an unstarted application scope.
    """
    with pytest.raises(ApplicationLifecycleError):
        _ = Application().services


@pytest.mark.anyio
@pytest.mark.integration
async def test_application_rejects_repeated_startup() -> None:
    """Reject an ambiguous second start and close the first container.

    A failed repeated start must not leak the active resolver container.
    """
    application = Application()
    await application.startup()

    with pytest.raises(ApplicationLifecycleError):
        await application.startup()

    await application.shutdown()


@pytest.mark.integration
@pytest.mark.anyio
async def test_shutdown_is_idempotent_and_prevents_restart() -> None:
    """Keep shutdown safe and make the lifecycle terminal.

    Applications cannot restart after their owned resources are closed.
    """
    application = Application()
    await application.shutdown()
    await application.shutdown()

    with pytest.raises(ApplicationLifecycleError):
        await application.startup()

    with pytest.raises(ApplicationLifecycleError):
        _ = application.services
