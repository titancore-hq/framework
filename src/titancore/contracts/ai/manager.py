"""Define the public AI manager contract.

Framework implementations retain execution and lifecycle ownership.
"""

from collections.abc import Sequence
from typing import Protocol

from titancore.contracts.ai.agent import Agent
from titancore.contracts.ai.conversation import Conversation
from titancore.contracts.ai.workflow import Workflow


class AIManager(Protocol):
    """Define the public AI manager boundary.

    Implementations compose existing framework services.
    """

    def agent(self, name: str = "default") -> Agent[str]:
        """Create an independent fluent agent configuration.

        Args:
            name: Stable identity used for persistent conversations.

        Returns:
            A text agent using the configured default provider.
        """
        ...

    def conversation(self, name: str, thread_id: str) -> Conversation:
        """Select the public history for an application conversation.

        Args:
            name: Stable agent identity.
            thread_id: Application-owned conversation identifier.

        Returns:
            A history reader using the existing checkpoints.
        """
        ...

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
        ...

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Generate vectors aligned with their input texts.

        Args:
            texts: Ordered application source texts.

        Returns:
            Provider-generated vectors.
        """
        ...

    async def close(self) -> None:
        """Release execution adapters without closing borrowed dependencies.

        The application owns the cache connection lifecycle.
        """
        ...


__all__ = ["AIManager"]
