"""Register one application-owned repository through native Dishka.

Each provided contract resolves to the same configuration object.
"""

from titanspan.container import Provider, Scope, provide
from titanspan.contracts.config import (
    ConfigReader,
    ConfigRepository,
    ConfigWriter,
)


class ConfigServiceProvider(Provider):
    """Expose repository capabilities through the application graph.

    Dishka owns application-scoped caching; the provider owns no lifecycle.
    """

    def __init__(self, repository: ConfigRepository) -> None:
        """Retain the repository composed for one application.

        Args:
            repository: Validated application configuration values.
        """
        super().__init__()
        self._repository = repository

    @provide(scope=Scope.APP)
    def contract(self) -> ConfigRepository:
        """Expose the repository's combined reader and writer contract.

        Returns:
            The same repository used by all configuration capabilities.
        """
        return self._repository

    @provide(scope=Scope.APP)
    def reader(self) -> ConfigReader:
        """Expose the read-only configuration capability.

        Returns:
            The application's canonical repository.
        """
        return self._repository

    @provide(scope=Scope.APP)
    def writer(self) -> ConfigWriter:
        """Expose the configuration mutation capability.

        Returns:
            The application's canonical repository.
        """
        return self._repository


__all__ = ["ConfigServiceProvider"]
