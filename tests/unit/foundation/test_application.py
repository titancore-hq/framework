"""Verify foundation application configuration and lifecycle boundaries.

This declaration defines a documented Titancore boundary.
"""

from pathlib import Path
from typing import Self

import pytest

from titancore import Application
from titancore.config import Repository
from titancore.contracts import Application as ApplicationContract
from titancore.facades import App
from titancore.foundation import ApplicationLifecycleError
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.support import Env

pytestmark = pytest.mark.unit


class RecordingBootstrapper:
    """Record one externally supplied bootstrapper invocation.

    The recorder makes the caller-controlled order observable.
    """

    def __init__(self, name: str, calls: list[tuple[str, bool]]) -> None:
        """Create a recorder with a stable name and output list.

        Args:
            name: Name recorded when this bootstrapper runs.
            calls: Mutable list receiving invocation details.
        """
        self.name = name
        self.calls = calls

    def bootstrap(self, app: ApplicationContract) -> None:
        """Record the bootstrap order and lifecycle state.

        Args:
            app: Application being bootstrapped.
        """
        self.calls.append((self.name, app.has_been_bootstrapped()))


class FailingNative:
    """Raise during application startup to verify facade cleanup.

    The double implements only the lifecycle hooks used by this test.
    """

    async def __aenter__(self) -> Self:
        """Raise the startup failure consumed by ``Application``.

        This exercises application facade cleanup after delegated failure.
        """
        message = "application native startup failed"
        raise RuntimeError(message)

    async def close(self, _exception: BaseException | None = None) -> None:
        """Provide the native close hook required by the application.

        The failure double has no resources to release.
        """
        del _exception


def test_application_runs_external_bootstrappers_in_order() -> None:
    """Run the caller-provided bootstrapper sequence exactly once.

    The application should not require a hard-coded loader list to compose.
    """
    calls: list[tuple[str, bool]] = []
    application = Application()

    application.bootstrap_with(
        (
            RecordingBootstrapper("environment", calls),
            RecordingBootstrapper("configuration", calls),
        )
    )

    assert calls == [("environment", False), ("configuration", False)]
    application.bootstrap_with((RecordingBootstrapper("ignored", calls),))
    assert calls == [("environment", False), ("configuration", False)]
    assert not hasattr(application, "set_context")


def test_application_rejects_recursive_bootstrap_and_can_retry() -> None:
    """Reject recursive bootstrap before a second sequence can run.

    A failed attempt leaves the application available for a later retry.
    """
    application = Application()
    calls: list[tuple[str, bool]] = []
    retry = RecordingBootstrapper("retry", calls)

    class RecursiveBootstrapper:
        """Attempt to run another sequence during bootstrap.

        The nested sequence uses the same application.
        """

        def bootstrap(self, app: ApplicationContract) -> None:
            """Try to bootstrap the application again.

            Args:
                app: Application whose sequence is already running.
            """
            app.bootstrap_with((retry,))

    with pytest.raises(ApplicationLifecycleError, match="already running"):
        application.bootstrap_with((RecursiveBootstrapper,))

    assert calls == []
    assert not application.has_been_bootstrapped()
    application.bootstrap_with((retry,))
    assert calls == [("retry", False)]


def test_application_repositories_are_bound_during_bootstrap(
    tmp_path: Path,
) -> None:
    """Expose repositories only after their bootstrapper binds them.

    Repository construction belongs to the bootstrap boundary, not the
    application constructor.
    """
    application = Application(base_path=tmp_path)

    with pytest.raises(ApplicationLifecycleError):
        _ = application[Env]
    with pytest.raises(ApplicationLifecycleError):
        _ = application[Repository]

    application.bootstrap_with(default_bootstrappers())

    assert isinstance(application[Env], Env)
    assert isinstance(application[Repository], Repository)


def test_application_exposes_environment_file_configuration(
    tmp_path: Path,
) -> None:
    """Resolve a selected environment file beneath the application root.

    This declaration defines a documented Titancore boundary.
    """
    application = Application(base_path=tmp_path)

    assert application.load_environment_from("config/.env") is application
    assert application.environment_file_path == (
        tmp_path.resolve() / "config" / ".env"
    )
    assert not application.has_been_bootstrapped()


def test_environment_file_cannot_change_after_bootstrap(
    tmp_path: Path,
) -> None:
    """Reject configuration changes after the bootstrap boundary.

    This declaration defines a documented Titancore boundary.
    """
    application = Application(base_path=tmp_path)
    application.bootstrap_with(default_bootstrappers())

    with pytest.raises(ApplicationLifecycleError):
        application.load_environment_from("other.env")


@pytest.mark.anyio
async def test_lifecycle_hooks_run_around_startup_and_shutdown() -> None:
    """Run framework-shaped callbacks at the application lifecycle edges.

    Booting callbacks run before startup, booted callbacks run after startup,
    and terminating callbacks run before the container closes.
    """
    events: list[tuple[str, bool]] = []
    application = Application()
    application.booting(lambda app: events.append(("booting", app.is_booted())))
    application.booted(lambda app: events.append(("booted", app.is_booted())))
    application.terminating(
        lambda app: events.append(("terminating", app.is_booted()))
    )

    await application.startup()
    await application.shutdown()

    assert events == [
        ("booting", False),
        ("booted", True),
        ("terminating", True),
    ]


@pytest.mark.anyio
async def test_booted_hook_runs_immediately_after_startup() -> None:
    """Invoke late booted registrations immediately after application boot.

    framework-style ``booted`` listeners run at registration time after boot.
    """
    application = Application()
    await application.startup()
    events: list[bool] = []

    application.booted(lambda app: events.append(app.is_booted()))

    assert events == [True]
    await application.shutdown()


@pytest.mark.anyio
async def test_shutdown_makes_application_terminal() -> None:
    """Prevent startup and service access after shutdown.

    This declaration defines a documented Titancore boundary.
    """
    application = Application()
    application.instance("audit", object())
    await application.shutdown()

    with pytest.raises(ApplicationLifecycleError):
        await application.startup()
    with pytest.raises(ApplicationLifecycleError):
        _ = application.services

    with pytest.raises(ApplicationLifecycleError):
        application.bootstrap_with(())

    with pytest.raises(ApplicationLifecycleError, match="closed"):
        await application.get("audit")
    with pytest.raises(ApplicationLifecycleError, match="closed"):
        application.make("audit")


@pytest.mark.anyio
async def test_termination_runs_callbacks_after_a_failure() -> None:
    """Complete cleanup when an earlier termination callback raises.

    The application reports callback failures after cleanup.
    """
    application = Application()
    calls: list[bool] = []

    def fail(_application: Application) -> None:
        """Simulate a resource finalizer failure.

        A later finalizer should still run.
        """
        message = "finalizer failed"
        raise RuntimeError(message)

    application.terminating(fail)
    application.terminating(lambda _app: calls.append(True))
    with pytest.raises(ExceptionGroup, match="termination failed"):
        await application.shutdown()
    await application.shutdown()
    assert calls == [True]


@pytest.mark.anyio
async def test_nested_application_lifetimes_restore_facade_owner() -> None:
    """Bind facades to the application that owns each async context.

    Entering another application temporarily replaces the owner.
    """
    outer = Application()
    inner = Application()

    async with outer:
        assert App.application() is outer
        async with inner:
            assert App.application() is inner
        assert App.application() is outer


@pytest.mark.anyio
async def test_startup_failure_clears_the_application_facade(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Clear ``App`` when the delegated resolver cannot start.

    A failed application must not leave a stale facade owner behind.
    """
    application = Application()
    monkeypatch.setattr(application, "_native", FailingNative())
    monkeypatch.setattr(application, "_dirty", False)

    with pytest.raises(
        RuntimeError,
        match="application native startup failed",
    ):
        await application.startup()

    with pytest.raises(RuntimeError, match="no active application"):
        App.application()
