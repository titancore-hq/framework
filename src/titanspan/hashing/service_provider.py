"""Register the application-configured hasher with native Dishka.

The provider shares the canonical Config repository and one stable manager.
"""

from collections.abc import Mapping

from titanspan.container import Provider, Scope, provide

# Dishka resolves provider method annotations when compiling the graph.
from titanspan.contracts.config import ConfigRepository
from titanspan.contracts.hashing import Hasher
from titanspan.hashing.manager import HasherFactory, HashingManager


class HashingServiceProvider(Provider):
    """Compose a bounded native hasher for one application.

    Dishka owns manager and hasher caching in the application scope.
    """

    def __init__(
        self,
        *,
        drivers: Mapping[str, HasherFactory] | None = None,
    ) -> None:
        """Retain custom hasher factories for this provider instance.

        Args:
            drivers: Optional application-owned algorithm factories.
        """
        super().__init__()
        self._drivers = dict(drivers or {})

    @provide(scope=Scope.APP)
    def manager(self, repository: ConfigRepository) -> HashingManager:
        """Build one manager from the canonical configuration source.

        Args:
            repository: Active application configuration repository.

        Returns:
            One manager with its driver selection frozen.
        """
        return HashingManager.from_repository(
            repository,
            drivers=self._drivers,
        )

    @provide(scope=Scope.APP)
    def hasher(self, manager: HashingManager) -> Hasher:
        """Expose the selected driver through its contract.

        Args:
            manager: Application-owned hashing manager.

        Returns:
            The stable hasher selected by the manager.
        """
        return manager.hasher()


__all__ = ["HashingServiceProvider"]
