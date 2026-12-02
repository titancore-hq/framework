"""Verify environment-file loading at the bootstrap boundary.

This declaration defines a documented Titancore boundary.
"""

from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest

from titancore.foundation.bootstrap import (
    LoadConfiguration,
    LoadEnvironmentVariables,
)
from titancore.support import Env

if TYPE_CHECKING:
    from titancore.config import Repository
    from titancore.contracts import Application

pytestmark = pytest.mark.unit


class FakeApplication:
    """Provide the bootstrap members needed by the loader.

    This declaration defines a documented Titancore boundary.
    """

    def __init__(self, path: Path) -> None:
        """Create a fake application rooted at the supplied env file.

        This declaration defines a documented Titancore boundary.
        """
        self.environment_file_path = path
        self._context: dict[object, object] = {Env: Env()}

    def __getitem__(self, key: object) -> object:
        """Resolve one repository through array-style access.

        Args:
            key: Repository key registered by a bootstrapper.

        Returns:
            The registered repository.
        """
        return self._context[key]

    def make(self, key: object) -> object:
        """Resolve a previously bound bootstrap repository.

        Args:
            key: Registered repository class or alias.

        Returns:
            The repository belonging to this application.
        """
        return self[key]

    def instance(self, abstract: object, value: object) -> "FakeApplication":
        """Register one repository through the public container API.

        Args:
            abstract: Native repository key.
            value: Repository instance to register.

        Returns:
            This fake application for fluent composition.
        """
        self._context[abstract] = value
        return self

    def alias(self, abstract: object, alias: object) -> "FakeApplication":
        """Register the application-facing alias for a repository.

        Args:
            abstract: Native repository key.
            alias: String key used by array-style access.

        Returns:
            This fake application for fluent composition.
        """
        self._context[alias] = self._context[abstract]
        return self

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

    This declaration defines a documented Titancore boundary.
    """
    environment_file = tmp_path / ".env.test"
    environment_file.write_text(
        "TITANCORE_NAME=from-file\n"
        "TITANCORE_ENABLED=true\n"
        "TITANCORE_NULL=null\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TITANCORE_NAME", "from-process")

    application = FakeApplication(environment_file)
    LoadEnvironmentVariables().bootstrap(cast("Application", application))

    environment = cast("Env", application["env"])
    assert environment.string("TITANCORE_NAME") == "from-process"
    assert environment.boolean("TITANCORE_ENABLED") is True
    assert environment.get("TITANCORE_NULL") is None


def test_loader_ignores_unset_dotenv_entries(tmp_path: Path) -> None:
    """Skip dotenv keys with no assigned value.

    This declaration defines a documented Titancore boundary.
    """
    environment_file = tmp_path / ".env.test"
    environment_file.write_text("TITANCORE_UNSET\n", encoding="utf-8")
    application = FakeApplication(environment_file)

    LoadEnvironmentVariables().bootstrap(cast("Application", application))

    environment = cast("Env", application["env"])
    assert not environment.has("TITANCORE_UNSET")


def test_configuration_loader_reads_yaml_groups(tmp_path: Path) -> None:
    """Load each YAML file into a repository group named by its stem.

    The file stem becomes the first segment of every configuration path.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text(
        "name: Titancore\ndebug: false\n",
        encoding="utf-8",
    )
    application = FakeApplication(tmp_path / ".env.test")

    LoadConfiguration().bootstrap(cast("Application", application))

    configuration = cast("Repository", application["config"])
    assert configuration("app.name") == "Titancore"
    assert configuration.boolean("app.debug") is False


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

    configuration = cast("Repository", application["config"])
    assert configuration.dict("app") == {}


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
