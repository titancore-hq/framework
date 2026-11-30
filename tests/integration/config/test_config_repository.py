"""Verify one application-owned configuration repository.

The Config facade and Support helper share the same repository per app.
"""

from pathlib import Path

import pytest

from titanspan.config.application import AppConfig
from titanspan.facades import Config
from titanspan.foundation import ApplicationSettings, bootstrap
from titanspan.support import config

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_config_helper_and_facade_share_isolated_repositories() -> None:
    """Share mutations within an app and isolate a later application.

    Returns:
        None.
    """
    first_settings = ApplicationSettings(app=AppConfig(name="First"))
    second_settings = ApplicationSettings(app=AppConfig(name="Second"))

    async with bootstrap(first_settings):
        repository = Config.repository()
        assert Config.get("database.url") is None
        assert Config.get("cache.default") == "memory"
        assert Config.get("ai.model") is None
        assert config() is repository
        Config.set("app.name", "Changed")
        assert config("app.name") == "Changed"

    async with bootstrap(second_settings):
        assert Config.get("app.name") == "Second"


async def test_bootstrap_loads_typed_settings_from_application_dotenv(
    tmp_path: Path,
) -> None:
    """Load a rooted dotenv source through Pydantic Settings.

    Args:
        tmp_path: Isolated application root containing trusted configuration.

    Returns:
        None.
    """
    (tmp_path / ".env").write_text(
        "APP__NAME=dotenv-name\n",
        encoding="utf-8",
    )

    async with bootstrap(base_path=tmp_path):
        assert Config.get("app.name") == "dotenv-name"
