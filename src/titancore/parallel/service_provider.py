"""Compose the application parallel service.

The container owns native resource lifetime.
"""

from __future__ import annotations

# The delegated factory resolver evaluates these annotations.
from collections.abc import AsyncIterator  # noqa: TC003

from titancore.config import Repository  # noqa: TC001
from titancore.container import Provider, Scope, provide
from titancore.contracts.parallel import (
    ParallelManager as ParallelManagerContract,
)
from titancore.parallel.manager import ParallelManager


class ParallelServiceProvider(Provider):
    """Register one application parallel manager.

    Native executor resources are created only on first use.
    """

    def __init__(self) -> None:
        """Expose the manager through its contract and service key.

        Aliases retain one application-owned service.
        """
        super().__init__()
        self.alias_service(ParallelManager, ParallelManagerContract)
        self.alias_service(ParallelManager, "parallel")

    @provide(scope=Scope.APP)
    async def provide_manager(
        self, config: Repository
    ) -> AsyncIterator[ParallelManager]:
        """Provide configured pools and close them at shutdown.

        Args:
            config: Application-owned configuration repository.

        Yields:
            Manager owning the resolved native pools.
        """
        driver = config.string("parallel.driver", "process")
        workers = (
            config.integer("parallel.workers")
            if config.has("parallel.workers")
            else None
        )
        manager = ParallelManager(driver, workers=workers)
        try:
            yield manager
        finally:
            await manager.close()


__all__ = ["ParallelServiceProvider"]
