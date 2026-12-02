"""Verify synchronous CLI entry and declaration scoping.

Async application behavior has separate real integration coverage.
"""

from pathlib import Path

import pytest

from titancore import Application
from titancore.console import Command
from titancore.facades import App, Artisan
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.foundation.console import Kernel

pytestmark = pytest.mark.unit


def test_console_sync_help_and_unscoped_declaration(tmp_path: Path) -> None:
    """Expose a native process entry and reject commands outside discovery.

    Args:
        tmp_path: Isolated application root.
    """
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    assert Kernel(application).handle(["--help"]) == 0
    assert App.current_application() is None
    with pytest.raises(RuntimeError, match="active kernel"):
        Artisan.command("invalid", lambda: None)


def test_console_output_and_secret_input_boundary(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Delegate terminal input and output without displaying the secret.

    Args:
        monkeypatch: Replaces only the terminal's native hidden-input call.
        capsys: Actual captured console output.
    """

    def read_secret(_prompt: str) -> str:
        """Replace only the native terminal input boundary.

        Args:
            _prompt: Terminal prompt supplied by the framework.

        Returns:
            Non-secret fixture input.
        """
        return "input"

    monkeypatch.setattr("titancore.console.command.getpass", read_secret)
    assert Command.secret("Password: ") == "input"
    Command.info("Safe output")
    assert capsys.readouterr().out == "Safe output\n"


def test_console_bootstraps_application_when_needed(tmp_path: Path) -> None:
    """Use shared defaults when the caller has not supplied bootstrap services.

    Args:
        tmp_path: Isolated application root.
    """
    application = Application(tmp_path)
    kernel = Kernel(application)
    kernel.command("hello", lambda: 0)
    assert kernel.handle(["hello"]) == 0
    assert application.has_been_bootstrapped()
    assert App.current_application() is None
