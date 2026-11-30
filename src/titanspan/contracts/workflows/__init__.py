"""Define stateful workflow invocation over native LangGraph APIs.

Graph compilation, execution, and checkpointing remain LangGraph behavior.
"""

from collections.abc import AsyncIterator, Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class WorkflowGraph[InputT, OutputT](Protocol):
    """Describe typed native workflow invocation and streaming.

    A thread identifier selects state only after application authorization.
    """

    async def ainvoke(
        self,
        graph_input: InputT,
        *,
        thread_id: str,
        config: Mapping[str, object] | None = None,
    ) -> OutputT:
        """Run the graph asynchronously for an authorized thread.

        Args:
            graph_input: Typed graph input.
            thread_id: Authorized LangGraph checkpoint thread identifier.
            config: Optional native graph execution settings.

        Returns:
            The graph's typed final result.
        """
        ...

    def astream(
        self,
        graph_input: InputT,
        *,
        thread_id: str,
        config: Mapping[str, object] | None = None,
    ) -> AsyncIterator[object]:
        """Stream native graph events for an authorized thread.

        Args:
            graph_input: Typed graph input.
            thread_id: Authorized LangGraph checkpoint thread identifier.
            config: Optional native graph execution settings.

        Returns:
            An asynchronous stream of native graph events.
        """
        ...


__all__ = ["WorkflowGraph"]
