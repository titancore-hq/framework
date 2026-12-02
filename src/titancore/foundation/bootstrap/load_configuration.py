"""Load application configuration files into the config repository.

Bootstrap discovers trusted file groups and delegates repository access.
"""

from __future__ import annotations

from collections.abc import Mapping
from runpy import run_path
from typing import TYPE_CHECKING, cast

from yaml import safe_load

from titancore.config import Repository
from titancore.contracts.config import ConfigRepository
from titancore.facades import App, Config

if TYPE_CHECKING:
    from titancore.contracts import Application


class LoadConfiguration:
    """Load native Python and YAML groups during application bootstrap.

    Each file becomes a dotted repository group named after its relative
    path. Python files export a ``config`` mapping; YAML remains literal.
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
        config = Repository()
        config_path = app.path("config")
        groups: set[str] = set()
        for source in sorted(config_path.rglob("*")):
            if (
                not source.is_file()
                or source.suffix not in {".py", ".yaml"}
                or source.name.startswith("_")
            ):
                continue
            group = ".".join(
                source.relative_to(config_path).with_suffix("").parts
            )
            if group in groups:
                message = f"Duplicate configuration group '{group}'."
                raise ValueError(message)
            groups.add(group)
            with App.using(app):
                loaded = (
                    run_path(str(source)).get("config")
                    if source.suffix == ".py"
                    else safe_load(source.read_text(encoding="utf-8"))
                )
            if source.suffix == ".py" and loaded is None:
                message = f"Configuration file '{source}' must contain a map."
                raise TypeError(message)
            if loaded is None:
                loaded = {}

            if not isinstance(loaded, Mapping):
                message = f"Configuration file '{source}' must contain a map."
                raise TypeError(message)

            values = cast("Mapping[str, object]", loaded)
            config.set(group, values)

        app.instance(Repository, config)
        app.alias(Repository, "config")
        app.alias(Repository, ConfigRepository)
        Config.set_repository(config)
        if hasattr(app, "terminating"):
            app.terminating(
                lambda _application: Config.clear_repository(config),
            )


__all__ = ["LoadConfiguration"]
