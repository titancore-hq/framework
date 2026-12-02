"""Verify native configuration participates in the existing bootstrap.

Trusted executable mappings consume the already loaded environment repository.
"""

from pathlib import Path
from typing import cast

import pytest

from titancore import Application
from titancore.config import Repository
from titancore.facades import App
from titancore.foundation.bootstrap import default_bootstrappers

pytestmark = pytest.mark.unit


def test_python_configuration_reads_loaded_environment(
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
    (tmp_path / "config/app.py").write_text(
        "from titancore.facades import Env\n"
        'config = {"name": Env.get("EXAMPLE_NAME", "default")}\n'
    )
    (tmp_path / "config/nested/service.yaml").write_text("enabled: true\n")
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    assert config.string("app.name") == "process"
    assert config.boolean("nested.service.enabled")


@pytest.mark.parametrize("content", ["config = []\n", "value = {}\n"])
def test_python_configuration_rejects_invalid_mapping(
    tmp_path: Path, content: str
) -> None:
    """Require an explicit mapping and reject ambiguous file groups.

    Args:
        tmp_path: Isolated root.
        content: Invalid executable configuration.
    """
    (tmp_path / "config").mkdir()
    (tmp_path / "config/app.py").write_text(content)
    with pytest.raises(TypeError, match="must contain a map"):
        Application(tmp_path).bootstrap_with(default_bootstrappers())


def test_configuration_rejects_duplicate_group(tmp_path: Path) -> None:
    """Reject competing file formats instead of silently replacing defaults.

    Args:
        tmp_path: Isolated root.
    """
    (tmp_path / "config").mkdir()
    (tmp_path / "config/app.py").write_text("config = {}\n")
    (tmp_path / "config/app.yaml").write_text("name: duplicate\n")
    with pytest.raises(ValueError, match="Duplicate configuration group"):
        Application(tmp_path).bootstrap_with(default_bootstrappers())


def test_configuration_scopes_environment_to_bootstrapping_application(
    tmp_path: Path,
) -> None:
    """Isolate executable config from an enclosing application's facade scope.

    Args:
        tmp_path: Root containing two independent applications.
    """
    applications: list[Application] = []
    for name in ("first", "second"):
        root = tmp_path / name
        (root / "config").mkdir(parents=True)
        (root / ".env").write_text(f"BOOTSTRAP_NAME={name}\n")
        (root / "config/app.py").write_text(
            "from titancore.facades import Env\n"
            'config = {"name": Env.get("BOOTSTRAP_NAME")}\n'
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
