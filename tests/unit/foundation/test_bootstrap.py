"""Verify environment-file loading at the bootstrap boundary.

This declaration defines a documented Titanspan boundary.
"""

from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest

from titanspan.config import Repository
from titanspan.foundation.bootstrap import (
    LoadConfiguration,
    LoadEnvironmentVariables,
)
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
        self._context: dict[object, object] = {}

    @property
    def env(self) -> Env:
        """Return the environment repository bound by its bootstrapper.

        This declaration defines a documented Titanspan boundary.
        """
        return cast("Env", self._context[Env])

    @property
    def config(self) -> Repository:
        """Return the configuration repository bound by its bootstrapper.

        This declaration defines a documented Titanspan boundary.
        """
        return cast("Repository", self._context[Repository])

    def set_context(self, key: object, value: object) -> None:
        """Bind one repository in the shared application context.

        This declaration defines a documented Titanspan boundary.
        """
        self._context[key] = value

    def path(self, *parts: str) -> Path:
        """Join trusted parts beneath the fake application root.

        Args:
            *parts: Relative paths requested by a bootstrapper.

        Returns:
            The joined path beneath the environment file's parent.
        """
        return self.environment_file_path.parent.joinpath(*parts)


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


def test_configuration_loader_reads_yaml_groups(tmp_path: Path) -> None:
    """Load each YAML file into a repository group named by its stem.

    The file stem becomes the first segment of every configuration path.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text(
        "name: Titanspan\ndebug: false\n",
        encoding="utf-8",
    )
    application = FakeApplication(tmp_path / ".env.test")

    LoadConfiguration().bootstrap(cast("Application", application))

    assert application.config("app.name") == "Titanspan"
    assert application.config.boolean("app.debug") is False


def test_configuration_loader_treats_empty_yaml_as_an_empty_group(
    tmp_path: Path,
) -> None:
    """Represent an empty YAML document as an empty configuration group.

    Empty files are valid groups and should not leave a null sentinel behind.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text("", encoding="utf-8")
    application = FakeApplication(tmp_path / ".env.test")

    LoadConfiguration().bootstrap(cast("Application", application))

    assert application.config.dict("app") == {}


def test_configuration_loader_rejects_non_mapping_yaml(
    tmp_path: Path,
) -> None:
    """Reject YAML documents that cannot form a configuration group.

    Scalar and sequence documents cannot provide named configuration keys.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text(
        "- invalid\n",
        encoding="utf-8",
    )
    application = FakeApplication(tmp_path / ".env.test")

    with pytest.raises(TypeError, match="must contain a map"):
        LoadConfiguration().bootstrap(cast("Application", application))
