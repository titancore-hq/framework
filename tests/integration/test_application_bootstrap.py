"""Verify Titanspan's small application bootstrap against Dishka.

These tests cover application paths, dependency resolution, and resource
cleanup through the installed dependency engine.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest

from titanspan import Application
from titanspan.dependencies import Provider, Scope, provide
from titanspan.foundation import ApplicationLifecycleError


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
def test_application_resolves_paths_from_its_base(
    tmp_path: Path,
) -> None:
    """Resolve application paths from an explicit root.

    Nested trusted segments remain beneath the selected base directory.
    """
    application = Application(base_path=tmp_path)

    assert application.base_path == tmp_path.resolve()
    assert application.path("config", "settings.toml") == (
        tmp_path.resolve() / "config" / "settings.toml"
    )


@pytest.mark.integration
def test_application_defaults_to_the_current_directory(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Use the working directory when no explicit base path is given.

    This keeps default application setup conventional for local projects.
    """
    monkeypatch.chdir(tmp_path)

    assert Application().base_path == tmp_path.resolve()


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
