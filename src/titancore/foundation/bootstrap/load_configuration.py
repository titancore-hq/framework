"""Load application configuration files into the config repository.

Bootstrap discovers trusted file groups and delegates repository access.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, cast

from titancore.config import Repository
from titancore.config.yaml_loader import YamlLoader
from titancore.contracts.config import ConfigRepository
from titancore.facades import Config
from titancore.support import Env

if TYPE_CHECKING:
    from pathlib import Path

    from titancore.contracts import Application


class LoadConfiguration:
    """Load YAML groups during application bootstrap.

    Each file becomes a dotted repository group named after its relative
    path. Environment references read the bootstrapped Env repository.
    The repository remains responsible for access and mutation;
    this bootstrap owns only file discovery and parsing.
    """

    def bootstrap(self, app: Application) -> None:
        """Load trusted application files into the configuration repository.

        Args:
            app: Application whose root and config repository are populated.

        Raises:
            TypeError: If a YAML file does not contain a mapping.
        """
        config_path = app.path("config")
        config = Repository()
        for source in self._sources(config_path):
            group = self._group(config_path, source)
            config.set(group, self._load(source, app))

        self._register(app, config)

    def _sources(self, config_path: Path) -> list[Path]:
        """Return the public YAML files beneath the config directory.

        Args:
            config_path: Trusted application configuration directory.

        Returns:
            Sorted files, excluding underscore-prefixed partials.
        """
        return sorted(
            source
            for source in config_path.rglob("*.yaml")
            if source.is_file() and not source.name.startswith("_")
        )

    def _group(self, config_path: Path, source: Path) -> str:
        """Return the dotted group name for one configuration file.

        Args:
            config_path: Trusted application configuration directory.
            source: Configuration file within that directory.

        Returns:
            The relative path without its suffix, joined by dots.
        """
        relative = source.relative_to(config_path).with_suffix("")
        return ".".join(relative.parts)

    def _load(self, source: Path, app: Application) -> Mapping[str, object]:
        """Parse one configuration file as a mapping.

        Args:
            source: Configuration file to parse.
            app: Application providing the environment repository.

        Returns:
            The parsed mapping, or an empty mapping for an empty document.

        Raises:
            TypeError: If the document does not contain a mapping.
        """
        loader = YamlLoader(
            source.read_text(encoding="utf-8"), cast("Env", app.make(Env))
        )
        try:
            loaded: object = loader.get_single_data()
        finally:
            loader.dispose()

        if loaded is None:
            return {}
        if not isinstance(loaded, Mapping):
            message = f"Configuration file '{source}' must contain a map."
            raise TypeError(message)
        return cast("Mapping[str, object]", loaded)

    def _register(self, app: Application, config: Repository) -> None:
        """Register the repository with the application and facade.

        Args:
            app: Application receiving the configuration repository.
            config: Loaded configuration repository.
        """
        app.instance(Repository, config)
        app.alias(Repository, "config")
        app.alias(Repository, ConfigRepository)
        Config.set_repository(config)
        if hasattr(app, "terminating"):
            app.terminating(
                lambda _application: Config.clear_repository(config),
            )


__all__ = ["LoadConfiguration"]
