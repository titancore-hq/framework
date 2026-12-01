"""Load application configuration files into the config repository.

Bootstrap discovers YAML groups and leaves access semantics to Repository.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, cast

from yaml import safe_load

from titanspan.config import Repository
from titanspan.contracts.config import ConfigRepository
from titanspan.facades import Config

if TYPE_CHECKING:
    from titanspan.contracts import Application


class LoadConfiguration:
    """Load YAML configuration groups during application bootstrap.

    Each ``config/*.yaml`` file becomes a repository group named after its
    file stem. The repository remains responsible for access and mutation;
    this bootstrap owns only file discovery and parsing.
    """

    def bootstrap(self, app: Application) -> None:
        """Load trusted YAML files into the application repository.

        Args:
            app: Application whose root and config repository are populated.

        Raises:
            TypeError: If a YAML file does not contain a mapping.
        """
        config = Repository()
        config_path = app.path("config")
        for source in sorted(config_path.glob("*.yaml")):
            loaded = safe_load(source.read_text(encoding="utf-8"))
            if loaded is None:
                loaded = {}

            if not isinstance(loaded, Mapping):
                message = f"Configuration file '{source}' must contain a map."
                raise TypeError(message)

            values = cast("Mapping[str, object]", loaded)
            config.set(source.stem, values)

        app.instance(Repository, config)
        app.alias(Repository, "config")
        app.alias(Repository, ConfigRepository)
        Config.set_repository(config)
        if hasattr(app, "terminating"):
            app.terminating(
                lambda _application: Config.clear_repository(config),
            )


__all__ = ["LoadConfiguration"]
