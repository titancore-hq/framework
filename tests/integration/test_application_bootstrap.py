"""Verify Titanspan's small application bootstrap against Dishka.

These tests cover dependency resolution and resource
cleanup through the installed dependency engine.
"""

from collections.abc import Iterator

import pytest
from httpx import AsyncClient

from titanspan import Application
from titanspan.dependencies import Provider, Scope, provide
from titanspan.foundation import ApplicationLifecycleError
from titanspan.http_client import HttpClientProvider


class ManagedResource:
    """Represent a dependency whose lifetime Dishka owns.

    Its final state demonstrates container-managed cleanup.
    """

    def __init__(self) -> None:
        """Start the resource in an open state.

        Dishka closes it when the application shuts down.
        """
        self.closed = False


class ResourceProvider(Provider):
    """Provide one application-scoped resource for lifecycle checks.

    The provider uses Dishka's real resource lifecycle support.
    """

    @provide(scope=Scope.APP)
    def resource(self) -> Iterator[ManagedResource]:
        """Yield a resource and record Dishka's finalization.

        The ``finally`` block observes the delegated cleanup callback.
        """
        resource = ManagedResource()
        try:
            yield resource
        finally:
            resource.closed = True


@pytest.mark.integration
@pytest.mark.anyio
async def test_application_closes_dishka_resources() -> None:
    """Delegate provider resolution and cleanup to Dishka.

    The resource remains open during use and closes at application exit.
    """
    application = Application(providers=(ResourceProvider(),))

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

    A failed repeated start must not leak the active Dishka container.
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


@pytest.mark.integration
@pytest.mark.anyio
async def test_http_client_provider_shares_and_closes_client() -> None:
    """Share one native HTTPX client for the application lifetime.

    Verify that shutdown closes the client and its connection pool.
    """
    async with Application(providers=(HttpClientProvider(),)) as application:
        client = await application.services.get(AsyncClient)
        assert client is await application.services.get(AsyncClient)
        assert not client.is_closed

    assert client.is_closed
