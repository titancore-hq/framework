"""Verify configuration bootstrap loads trusted YAML groups.

The tests exercise file discovery, parsing, and repository registration.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest

from titancore import Application
from titancore.config import Repository
from titancore.contracts.config import ConfigRepository
from titancore.facades import App, Config
from titancore.foundation.bootstrap import LoadConfiguration
from titancore.support import Env

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def restore_facade_owner() -> Iterator[None]:
    """Restore facade state around each configuration bootstrap test.

    Yields:
        Control to the test with the previous owner recorded.
    """
    previous = App.current_application()
    try:
        yield
    finally:
        Config.set_repository(None)
        App.set_application(previous)


def test_loads_public_yaml_into_dotted_groups(tmp_path: Path) -> None:
    """Load nested YAML files and ignore partials and non-YAML files.

    Args:
        tmp_path: Isolated application root.
    """
    config_path = tmp_path / "config"
    (config_path / "nested").mkdir(parents=True)
    (config_path / "app.yaml").write_text("name: Titancore\n", encoding="utf-8")
    (config_path / "nested/service.yaml").write_text(
        "enabled: true\n", encoding="utf-8"
    )
    (config_path / "_partial.yaml").write_text(
        "hidden: true\n", encoding="utf-8"
    )
    (config_path / "settings.yml").write_text(
        "ignored: true\n", encoding="utf-8"
    )
    application = Application(tmp_path)

    application.bootstrap_with((LoadConfiguration,))

    repository = cast("Repository", application.make(Repository))
    assert repository.string("app.name") == "Titancore"
    assert repository.boolean("nested.service.enabled") is True
    assert not repository.has("_partial")
    assert not repository.has("settings")


def test_resolves_environment_directives(tmp_path: Path) -> None:
    """Read environment references from the bound application repository.

    Args:
        tmp_path: Isolated application root.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text(
        "name: !env [APP_NAME, fallback]\n", encoding="utf-8"
    )
    application = Application(tmp_path)
    application.instance(Env, Env({"APP_NAME": "resolved"}))

    application.bootstrap_with((LoadConfiguration,))

    repository = cast("Repository", application.make(Repository))
    assert repository.string("app.name") == "resolved"


def test_treats_empty_yaml_as_an_empty_group(tmp_path: Path) -> None:
    """Represent an empty YAML document as an empty configuration group.

    Args:
        tmp_path: Isolated application root.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text("", encoding="utf-8")
    application = Application(tmp_path)

    application.bootstrap_with((LoadConfiguration,))

    repository = cast("Repository", application.make(Repository))
    assert repository.dict("app") == {}


@pytest.mark.parametrize("document", ["- invalid\n", "scalar\n"])
def test_rejects_documents_that_are_not_mappings(
    tmp_path: Path,
    document: str,
) -> None:
    """Reject YAML documents that cannot provide named configuration keys.

    Args:
        tmp_path: Isolated application root.
        document: Non-mapping YAML content to reject.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text(document, encoding="utf-8")
    application = Application(tmp_path)

    with pytest.raises(TypeError, match="must contain a map"):
        application.bootstrap_with((LoadConfiguration,))


def test_registers_contract_alias_and_facade(tmp_path: Path) -> None:
    """Register the loaded repository for contracts, aliases, and facades.

    Args:
        tmp_path: Isolated application root.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text("name: Titancore\n", encoding="utf-8")
    application = Application(tmp_path)

    application.bootstrap_with((LoadConfiguration,))

    repository = cast("Repository", application.make(Repository))
    assert application.make(ConfigRepository) is repository
    assert application[Repository] is repository
    with App.using(application):
        assert Config.get("app.name") == "Titancore"


@pytest.mark.anyio
async def test_shutdown_clears_the_facade_repository(tmp_path: Path) -> None:
    """Release the facade repository when the application shuts down.

    Args:
        tmp_path: Isolated application root.
    """
    config_path = tmp_path / "config"
    config_path.mkdir()
    (config_path / "app.yaml").write_text("name: Titancore\n", encoding="utf-8")
    application = Application(tmp_path)
    application.bootstrap_with((LoadConfiguration,))

    with App.using(application):
        assert Config.get("app.name") == "Titancore"

    await application.shutdown()

    assert Config.get("app.name") is None
