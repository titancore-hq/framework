"""Verify foundation application configuration and lifecycle boundaries.

This declaration defines a documented Titanspan boundary.
"""

from pathlib import Path

import pytest

from titanspan import Application
from titanspan.foundation import ApplicationLifecycleError

pytestmark = pytest.mark.unit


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
