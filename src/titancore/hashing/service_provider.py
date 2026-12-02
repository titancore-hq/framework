"""Compose configured hashing through the application container.

Explicit provider registration activates the module.
"""

from collections.abc import Mapping
from typing import cast

from titancore.config import Repository
from titancore.container import Provider, Scope, provide
from titancore.contracts.hashing import HashManager as HashManagerContract
from titancore.hashing.manager import HashManager


class HashingServiceProvider(Provider):
    """Provide one application-owned manager.

    Settings are read after configuration bootstrap.
    """

    def __init__(self) -> None:
        """Register the manager alias.

        The container owns manager resolution.
        """
        super().__init__()
        self.alias_service(HashManager, "hash")
        self.alias_service(HashManager, HashManagerContract)

    @provide(scope=Scope.APP)
    def provide_manager(self, config: Repository) -> HashManager:
        """Build the configured manager.

        Args:
            config: Application-owned configuration repository.

        Returns:
            Application-scoped manager.
        """
        values = config.get("hashing", {})
        if not isinstance(values, Mapping):
            message = "Hashing configuration must be a mapping."
            raise TypeError(message)
        settings = cast("Mapping[str, object]", values)
        return HashManager(settings)


__all__ = ["HashingServiceProvider"]
