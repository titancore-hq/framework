"""Verify maintenance commands share the native Foundation lifecycle.

The production command catalog and application Container drive the test.
"""

from pathlib import Path

import pytest

from titanspan.console.cli import console
from titanspan.console.testing import ConsoleTester
from titanspan.contracts.foundation import ServiceProvider
from titanspan.foundation import Application

pytestmark = pytest.mark.integration


def test_down_and_up_commands_toggle_application_state(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Persist maintenance transitions beneath the selected app root.

    Each command uses the canonical application factory and service graph.
    """

    def make_application(provider: ServiceProvider) -> Application:
        """Compose one command app with its Console provider.

        Args:
            provider: Output and nested Console services for this invocation.

        Returns:
            An unstarted application rooted at the temporary app directory.
        """
        return (
            Application.builder()
            .with_base_path(tmp_path)
            .with_service_provider(provider)
            .build()
        )

    monkeypatch.setattr(console, "_application_factory", make_application)
    marker = tmp_path / "storage" / "framework" / "maintenance"

    down = ConsoleTester(console).invoke(["down"])

    assert down.exit_code == 0
    assert marker.read_text(encoding="ascii") == "enabled"

    up = ConsoleTester(console).invoke(["up"])

    assert up.exit_code == 0
    assert marker.read_text(encoding="ascii") == "disabled"
