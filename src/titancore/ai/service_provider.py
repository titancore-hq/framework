"""Compose AI execution from the existing framework service graph.

No framework services are registered again by this feature provider.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from typing import cast

from titancore.ai.embeddings import Embeddings
from titancore.ai.manager import AIManager

# The delegated factory resolver evaluates these parameter annotations.
from titancore.cache import Repository as CacheRepository  # noqa: TC001
from titancore.config import Repository  # noqa: TC001
from titancore.container import Provider, Scope, provide
from titancore.contracts.ai import AIManager as AIManagerContract
from titancore.contracts.ai.embeddings import Embeddings as EmbeddingsContract
from titancore.contracts.concurrency import (
    ConcurrencyManager as ConcurrencyManagerContract,  # noqa: TC001
)
from titancore.contracts.container import (
    Container as ContainerContract,  # noqa: TC001
)
from titancore.contracts.logging import Logger as LoggerContract
from titancore.contracts.parallel import (
    ParallelManager as ParallelManagerContract,  # noqa: TC001
)
from titancore.logging import Logger


class AIServiceProvider(Provider):
    """Provide one AI manager over application-owned framework services.

    The dependency graph retains resource cleanup order.
    """

    def __init__(self) -> None:
        """Expose the manager through its contract and application key.

        Application providers remain registered by the application.
        """
        super().__init__()
        self.alias_service(AIManager, AIManagerContract)
        self.alias_service(AIManager, "ai")
        self.alias_service(Embeddings, EmbeddingsContract)

    @provide(scope=Scope.APP)
    def provide_embeddings(
        self, config: Repository, ai: AIManagerContract
    ) -> Embeddings:
        """Compose typed embeddings over the existing AI manager.

        Args:
            config: Application embedding configuration.
            ai: Canonical AI resource owner.

        Returns:
            A typed embedding adapter borrowing the model transport.
        """
        return Embeddings(config, ai)

    @provide(scope=Scope.APP)
    async def provide_manager(
        self,
        config: Repository,
        cache: CacheRepository,
        concurrency: ConcurrencyManagerContract,
        parallel: ParallelManagerContract,
        application: ContainerContract,
    ) -> AsyncIterator[AIManager]:
        """Create the AI manager after its configured dependencies resolve.

        Args:
            config: Application configuration repository.
            cache: Existing Redis cache connection owner.
            concurrency: Configured concurrency service.
            parallel: Configured native parallel service.
            application: Framework container for application tool classes.

        Yields:
            Application-owned AI execution manager.
        """
        values = config.get("ai", {})
        if not isinstance(values, Mapping):
            message = "AI configuration must be a mapping."
            raise TypeError(message)
        logger = (
            cast("LoggerContract", application.make(LoggerContract))
            if application.bound(LoggerContract)
            else Logger("ai")
        )
        manager = AIManager(
            cast("Mapping[str, object]", values),
            cache=cache,
            container=application,
            concurrency=concurrency,
            parallel=parallel,
            logger=logger,
        )
        try:
            yield manager
        finally:
            await manager.close()


__all__ = ["AIServiceProvider"]
