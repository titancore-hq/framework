"""Verify environment-file loading at the bootstrap boundary.

This declaration defines a documented Titanspan boundary.
"""

from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest

from titanspan.foundation.bootstrap import LoadEnvironmentVariables
from titanspan.support import Env

if TYPE_CHECKING:
    from titanspan.contracts import Application

pytestmark = pytest.mark.unit


class FakeApplication:
    """Provide the bootstrap members needed by the loader.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self, path: Path) -> None:
        """Create a fake application rooted at the supplied env file.

        This declaration defines a documented Titanspan boundary.
        """
        self.environment_file_path = path
        self.env = Env()


def test_loader_reads_dotenv_values_and_process_overrides(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Load dotenv values, normalize sentinels, and apply process precedence.

    This declaration defines a documented Titanspan boundary.
    """
    environment_file = tmp_path / ".env.test"
    environment_file.write_text(
        "TITANSPAN_NAME=from-file\n"
        "TITANSPAN_ENABLED=true\n"
        "TITANSPAN_NULL=null\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TITANSPAN_NAME", "from-process")

    application = FakeApplication(environment_file)
    LoadEnvironmentVariables().bootstrap(cast("Application", application))

    assert application.env.string("TITANSPAN_NAME") == "from-process"
    assert application.env.boolean("TITANSPAN_ENABLED") is True
    assert application.env.get("TITANSPAN_NULL") is None


def test_loader_ignores_unset_dotenv_entries(tmp_path: Path) -> None:
    """Skip dotenv keys with no assigned value.

    This declaration defines a documented Titanspan boundary.
    """
    environment_file = tmp_path / ".env.test"
    environment_file.write_text("TITANSPAN_UNSET\n", encoding="utf-8")
    application = FakeApplication(environment_file)

    LoadEnvironmentVariables().bootstrap(cast("Application", application))

    assert not application.env.has("TITANSPAN_UNSET")
