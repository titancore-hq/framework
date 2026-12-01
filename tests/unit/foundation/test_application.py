"""Verify foundation application configuration and lifecycle boundaries.

This declaration defines a documented Titanspan boundary.
"""

from pathlib import Path

import pytest

from titanspan import Application
from titanspan.config import Repository
from titanspan.contracts import Application as ApplicationContract
from titanspan.foundation import ApplicationLifecycleError
from titanspan.support import Env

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


def test_application_runs_external_bootstrappers_in_order() -> None:
    """Run the caller-provided bootstrapper sequence exactly once.

    The application should not require a hard-coded loader list to compose.
    """
    calls: list[tuple[str, bool]] = []
    application = Application(bootstrappers=())

    application.bootstrap_with(
        (
            RecordingBootstrapper("environment", calls),
            RecordingBootstrapper("configuration", calls),
        )
    )

    assert calls == [("environment", True), ("configuration", True)]
    application.bootstrap_with((RecordingBootstrapper("ignored", calls),))
    assert calls == [("environment", True), ("configuration", True)]
    assert not hasattr(application, "set_context")


def test_application_repositories_are_bound_during_bootstrap(
    tmp_path: Path,
) -> None:
    """Expose repositories only after their bootstrapper binds them.

    Repository construction belongs to the bootstrap boundary, not the
    application constructor.
    """
    application = Application(base_path=tmp_path)

    with pytest.raises(ApplicationLifecycleError):
        _ = application["env"]
    with pytest.raises(ApplicationLifecycleError):
        _ = application["config"]

    application.bootstrap()

    assert isinstance(application["env"], Env)
    assert isinstance(application["config"], Repository)


def test_application_exposes_environment_file_configuration(
    tmp_path: Path,
) -> None:
    """Resolve a selected environment file beneath the application root.

    This declaration defines a documented Titanspan boundary.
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

    This declaration defines a documented Titanspan boundary.
    """
    application = Application(base_path=tmp_path)
    application.bootstrap()

    with pytest.raises(ApplicationLifecycleError):
        application.load_environment_from("other.env")


@pytest.mark.anyio
async def test_shutdown_makes_application_terminal() -> None:
    """Prevent startup and service access after shutdown.

    This declaration defines a documented Titanspan boundary.
    """
    application = Application()
    await application.shutdown()

    with pytest.raises(ApplicationLifecycleError):
        await application.startup()
    with pytest.raises(ApplicationLifecycleError):
        _ = application.services

    with pytest.raises(ApplicationLifecycleError):
        application.bootstrap_with(())
