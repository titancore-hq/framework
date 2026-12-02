"""Verify YAML configuration participates in the existing bootstrap.

Declarative references consume the loaded environment repository.
"""

from pathlib import Path
from typing import cast

import pytest

from titancore import Application
from titancore.config import Repository
from titancore.facades import App
from titancore.foundation.bootstrap import default_bootstrappers

pytestmark = pytest.mark.unit


def test_yaml_configuration_reads_loaded_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Apply dotenv defaults and process precedence in discovered files.

    Args:
        tmp_path: Isolated application root.
        monkeypatch: Selects the higher-priority process value.
    """
    (tmp_path / "config/nested").mkdir(parents=True)
    (tmp_path / ".env").write_text("EXAMPLE_NAME=dotenv\n")
    monkeypatch.setenv("EXAMPLE_NAME", "process")
    (tmp_path / "config/app.yaml").write_text(
        "name: !env [EXAMPLE_NAME, default]\n"
    )
    (tmp_path / "config/nested/service.yaml").write_text("enabled: true\n")
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    assert config.string("app.name") == "process"
    assert config.boolean("nested.service.enabled")


def test_python_configuration_is_not_executed(tmp_path: Path) -> None:
    """Ignore executable files in the configuration directory.

    Args:
        tmp_path: Isolated application root.
    """
    (tmp_path / "config").mkdir()
    (tmp_path / "config/app.py").write_text("raise RuntimeError\n")
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    assert not config.has("app")


def test_configuration_scopes_environment_to_bootstrapping_application(
    tmp_path: Path,
) -> None:
    """Isolate YAML references from an enclosing application's facade scope.

    Args:
        tmp_path: Root containing two independent applications.
    """
    applications: list[Application] = []
    for name in ("first", "second"):
        root = tmp_path / name
        (root / "config").mkdir(parents=True)
        (root / ".env").write_text(f"BOOTSTRAP_NAME={name}\n")
        (root / "config/app.yaml").write_text(
            "name: !env [BOOTSTRAP_NAME, unknown]\n"
        )
        application = Application(root)
        if applications:
            with App.using(applications[0]):
                application.bootstrap_with(default_bootstrappers())
        else:
            application.bootstrap_with(default_bootstrappers())
        applications.append(application)
    configuration = cast("Repository", applications[1].make(Repository))
    assert configuration.string("app.name") == "second"
