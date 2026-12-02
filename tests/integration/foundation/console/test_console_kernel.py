"""Verify console execution shares application lifecycle and services.

Native parsing handles help and errors without starting HTTP routes.
"""

from pathlib import Path

import pytest

from titancore import Application
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.foundation.console import Kernel

COMMAND_STATUS = 7
USAGE_STATUS = 2

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_console_loads_routes_and_closes_application(
    tmp_path: Path,
) -> None:
    """Execute a declared command without requiring an HTTP kernel.

    Args:
        tmp_path: Isolated application root.
    """
    (tmp_path / "routes").mkdir()
    (tmp_path / "routes/console.py").write_text(
        "from titancore.facades import Artisan\n"
        'Artisan.command("example", lambda: 7)\n'
    )
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    stopped: list[bool] = []
    application.terminating(lambda _app: stopped.append(True))
    assert await Kernel(application).run(["example"]) == COMMAND_STATUS
    assert stopped == [True]


async def test_console_native_help_and_unknown_command(tmp_path: Path) -> None:
    """Preserve native parser statuses without opening application services.

    Args:
        tmp_path: Isolated root.
    """
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    kernel = Kernel(application)
    assert await kernel.run(["--help"]) == 0
    assert await kernel.run(["unknown"]) == USAGE_STATUS
