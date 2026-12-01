"""Compose configured filesystem through the application container.

Explicit provider registration activates the module.
"""

from collections.abc import AsyncIterator, Mapping
from pathlib import Path
from typing import cast

from titanspan.config import Repository
from titanspan.container import Provider, Scope, provide
from titanspan.contracts.filesystem import (
    FilesystemManager as FilesystemManagerContract,
)
from titanspan.filesystem.manager import FilesystemManager


class FilesystemServiceProvider(Provider):
    """Provide one application-owned manager.

    Settings are read after configuration bootstrap.
    """

    def __init__(self, base_path: str | Path = ".") -> None:
        """Register the manager alias.

        Args:
            base_path: Application root for relative local disk paths.
        """
        super().__init__()
        self._base_path = Path(base_path)
        self.alias_service(FilesystemManager, "filesystem")
        self.alias_service(FilesystemManager, FilesystemManagerContract)

    @provide(scope=Scope.APP)
    async def provide_manager(
        self, config: Repository
    ) -> AsyncIterator[FilesystemManager]:
        """Build the configured manager.

        Args:
            config: Application-owned configuration repository.

        Yields:
            Application-scoped manager.
        """
        values = config.get("filesystem", {})
        if not isinstance(values, Mapping):
            message = "Filesystem configuration must be a mapping."
            raise TypeError(message)
        settings = cast("Mapping[str, object]", values)
        manager = FilesystemManager(self._base_path, settings)
        try:
            yield manager
        finally:
            await manager.close()


__all__ = ["FilesystemServiceProvider"]
