"""Expose AI execution through the current application.

The facade delegates resource ownership to the application service provider.
"""

from titancore.contracts.ai import Agent, Conversation, Workflow
from titancore.contracts.ai import AIManager as AIManagerContract
from titancore.facades.app import App


class AI:
    """Resolve fluent agent and workflow builders from the application.

    Each builder retains independent configuration and execution identity.
    """

    @classmethod
    async def manager(cls) -> AIManagerContract:
        """Resolve the current application's AI manager.

        Returns:
            Configured AI execution service.
        """
        return await App.get(AIManagerContract)

    @classmethod
    async def agent(cls, name: str = "default") -> Agent[str]:
        """Create an agent using the application's configured services.

        Args:
            name: Stable identity for persistent conversations.

        Returns:
            Fluent agent builder.
        """
        return (await cls.manager()).agent(name)

    @classmethod
    async def conversation(cls, name: str, thread_id: str) -> Conversation:
        """Select conversation history from the application AI service.

        Args:
            name: Stable agent identity.
            thread_id: Application-owned conversation identifier.

        Returns:
            The public conversation history boundary.
        """
        return (await cls.manager()).conversation(name, thread_id)

    @classmethod
    async def workflow[StateT](
        cls, name: str, schema: type[StateT]
    ) -> Workflow[StateT]:
        """Create a durable workflow using the application service graph.

        Args:
            name: Stable application workflow identity.
            schema: Application TypedDict state definition.

        Returns:
            Fluent durable workflow builder.
        """
        return (await cls.manager()).workflow(name, schema)


__all__ = ["AI"]
