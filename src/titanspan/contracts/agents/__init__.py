"""Define the stable invocation boundary for application agents.

Agent implementations may delegate execution to native graph libraries.
"""

from typing import Protocol, runtime_checkable


@runtime_checkable
class AgentRunner[InputT, OutputT](Protocol):
    """Describe one authorized asynchronous agent invocation.

    Application identity and thread authorization remain application-owned.
    """

    async def run(
        self,
        task: InputT,
        *,
        thread_id: str | None = None,
    ) -> OutputT:
        """Run the agent with an optional persisted conversation thread.

        Args:
            task: Typed task supplied to the agent.
            thread_id: Authorized native checkpoint thread identifier.

        Returns:
            The agent's typed result.
        """
        ...


__all__ = ["AgentRunner"]
