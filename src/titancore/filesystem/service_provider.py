"""Compose configured filesystem through the application container.

Framework provider registration activates the module during bootstrap.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from typing import cast

# The delegated factory resolver evaluates these parameter annotations.
from titancore.config import Repository  # noqa: TC001
from titancore.container import Provider, Scope, provide
from titancore.contracts import Application  # noqa: TC001
from titancore.contracts.filesystem import (
    FilesystemManager as FilesystemManagerContract,
)
from titancore.filesystem.manager import FilesystemManager


class FilesystemServiceProvider(Provider):
    """Provide one application-owned manager.

    Settings are read after configuration bootstrap.
    """

    def __init__(self) -> None:
        """Register the manager alias.

        The container owns manager resolution and cleanup.
        """
        super().__init__()
        self.alias_service(FilesystemManager, "filesystem")
        self.alias_service(FilesystemManager, FilesystemManagerContract)

    @provide(scope=Scope.APP)
    async def provide_manager(
        self, config: Repository, application: Application
    ) -> AsyncIterator[FilesystemManager]:
        """Build the configured manager.

        Relative local disk paths resolve beneath the application root.

        Args:
            config: Application-owned configuration repository.
            application: Application whose root owns relative disk paths.

        Yields:
            Application-scoped manager.
        """
        values = config.get("filesystem", {})
        if not isinstance(values, Mapping):
            message = "Filesystem configuration must be a mapping."
            raise TypeError(message)
        settings = cast("Mapping[str, object]", values)
        manager = FilesystemManager(application.base_path, settings)
        try:
            yield manager
        finally:
            await manager.close()


__all__ = ["FilesystemServiceProvider"]
