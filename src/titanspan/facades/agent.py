"""Run application agent declarations through the facade namespace.

The declaration owns execution options and resolves native services.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from langgraph.types import Command

    from titanspan.agents.agent import Agent as Declaration
    from titanspan.agents.agent import AgentGraph, AgentInput, AgentResult


class Agent:
    """Expose agent invocation and native graph access.

    Pass an application-defined agent declaration.
    """

    @staticmethod
    async def run(
        agent: type[Declaration],
        prompt: AgentInput | Command[object],
        *,
        user_id: str | None = None,
        thread_id: str | None = None,
    ) -> AgentResult:
        """Run the agent and return native state.

        The application supplies authorized identifiers.
        """
        return await agent.run(prompt, user_id=user_id, thread_id=thread_id)

    @staticmethod
    async def native(agent: type[Declaration]) -> AgentGraph:
        """Compile the declaration as a native LangGraph graph.

        The caller controls native configuration and context.
        """
        return await agent.native()
