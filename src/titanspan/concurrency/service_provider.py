"""Compose the application concurrency service.

The container owns native resource lifetime.
"""

from titanspan.concurrency.manager import ConcurrencyManager
from titanspan.container import Provider, Scope, provide
from titanspan.contracts.concurrency import (
    ConcurrencyManager as ConcurrencyManagerContract,
)


class ConcurrencyServiceProvider(Provider):
    """Register one application concurrency manager.

    Native executor resources are created only on first use.
    """

    def __init__(self) -> None:
        """Expose the manager through its contract and service key.

        Aliases retain one application-owned service.
        """
        super().__init__()
        self.alias_service(ConcurrencyManager, ConcurrencyManagerContract)
        self.alias_service(ConcurrencyManager, "concurrency")

    @provide(scope=Scope.APP)
    def provide_manager(self) -> ConcurrencyManager:
        """Provide the structured concurrency manager.

        Returns:
            Stateless application concurrency service.
        """
        return ConcurrencyManager()


__all__ = ["ConcurrencyServiceProvider"]
