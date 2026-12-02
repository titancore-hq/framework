"""Compose AI execution services through application-owned dependencies.

The manager owns adapters rather than an execution engine or scheduler.
"""

from collections.abc import Mapping, Sequence

from titancore.ai.agents.agent import Agent
from titancore.ai.exceptions import AIError
from titancore.ai.memory.conversation import Conversation
from titancore.ai.resources import Resources
from titancore.ai.workflows.workflow import Workflow
from titancore.cache.repository import Repository
from titancore.contracts.ai.manager import AIManager as AIManagerContract
from titancore.contracts.concurrency import (
    ConcurrencyManager as ConcurrencyManagerContract,
)
from titancore.contracts.container import Container
from titancore.contracts.logging import Logger as LoggerContract
from titancore.contracts.parallel import (
    ParallelManager as ParallelManagerContract,
)


class AIManager(AIManagerContract):
    """Compose application agents and Redis-backed durable workflows.

    Redis connections remain owned by the existing cache repository.
    """

    def __init__(
        self,
        configuration: Mapping[str, object] | None = None,
        *,
        cache: Repository | None = None,
        container: Container | None = None,
        concurrency: ConcurrencyManagerContract | None = None,
        parallel: ParallelManagerContract | None = None,
        logger: LoggerContract | None = None,
    ) -> None:
        """Retain the application dependencies for execution adapters.

        Args:
            configuration: Application AI provider configuration.
            cache: Existing Redis cache repository for checkpoints.
            container: Framework resolver for application tool classes.
            concurrency: Existing application concurrency service.
            parallel: Existing application parallel service.
            logger: Application-owned logger.
        """
        self._resources = Resources(
            configuration,
            cache=cache,
            container=container,
            concurrency=concurrency,
            parallel=parallel,
            logger=logger,
        )

    def agent(self, name: str = "default") -> Agent[str]:
        """Create an independent fluent agent configuration.

        Args:
            name: Stable identity used for persistent conversations.

        Returns:
            A text agent using the configured default provider.
        """
        self._resources.ensure_open()
        return Agent[str](name, self._resources)

    def conversation(self, name: str, thread_id: str) -> Conversation:
        """Select public dialogue history for an application conversation.

        Args:
            name: Stable agent identity.
            thread_id: Application-owned conversation identifier.

        Returns:
            A projection using the existing Redis checkpoints.
        """
        self._resources.ensure_open()
        return Conversation(name, thread_id, self._resources.checkpoints)

    def workflow[StateT](
        self, name: str, schema: type[StateT]
    ) -> Workflow[StateT]:
        """Create a named durable workflow builder.

        Args:
            name: Stable application workflow identity.
            schema: Application TypedDict state definition.

        Returns:
            A builder delegating execution to the graph engine.
        """
        self._resources.ensure_open()
        return Workflow(name, schema, self._resources)

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Generate vectors with the configured native embedding provider.

        Args:
            texts: Ordered application source texts.

        Returns:
            Provider-generated vectors aligned with the input texts.
        """
        self._resources.ensure_open()
        try:
            return await self._resources.models.embed(texts)
        except AIError:
            raise
        except Exception as error:
            message = "AI embedding generation failed."
            self._resources.logger.warning(
                message, context={"error": type(error).__name__}
            )
            raise AIError(message) from None

    async def close(self) -> None:
        """Release execution adapters without closing borrowed dependencies.

        The application owns the cache connection lifecycle.
        """
        await self._resources.close()


__all__ = ["AIManager"]
