"""Define the public AI workflow contract.

Framework implementations retain execution and lifecycle ownership.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self

if TYPE_CHECKING:
    from collections.abc import (
        AsyncGenerator,
        AsyncIterable,
        AsyncIterator,
        Awaitable,
        Callable,
        Iterable,
        Mapping,
        Sequence,
    )

    from titancore.contracts.ai.types import WorkflowStep
    from titancore.contracts.ai.workflow_state import WorkflowState


class Workflow[StateT](Protocol):
    """Define typed workflow construction, execution, and observation.

    Native graph types remain within the implementation boundary.
    """

    def step(self, name: str, action: WorkflowStep[StateT]) -> Self:
        """Append a state transformation to the native graph.

        Args:
            name: Stable step identifier.
            action: Sync or async callback returning state updates.

        Returns:
            This workflow builder.
        """
        ...

    def node(self, name: str, action: WorkflowStep[StateT]) -> Self:
        """Declare an application node for an explicitly connected graph.

        Args:
            name: Stable node identifier.
            action: Sync or async state transformation.

        Returns:
            This workflow builder.
        """
        ...

    def start_at(self, name: str) -> Self:
        """Select the first node in an explicitly connected graph.

        Args:
            name: Entry node identifier.

        Returns:
            This workflow builder.
        """
        ...

    def connect(self, source: str | Sequence[str], target: str) -> Self:
        """Connect nodes with native fan-out or joined fan-in semantics.

        Args:
            source: Source node or nodes that must all complete.
            target: Destination node identifier.

        Returns:
            This workflow builder.
        """
        ...

    def branch(
        self,
        source: str,
        condition: Callable[[StateT], str | Awaitable[str]],
        paths: Mapping[str, str | None],
    ) -> Self:
        """Delegate conditional routing to the existing graph engine.

        Args:
            source: Node whose result selects the next path.
            condition: Sync or async route label selector.
            paths: Route labels mapped to nodes or None to finish.

        Returns:
            This workflow builder.
        """
        ...

    def finish_at(self, name: str) -> Self:
        """Mark a terminal node in an explicitly connected graph.

        Args:
            name: Node after which execution finishes.

        Returns:
            This workflow builder.
        """
        ...

    def parallel_step(
        self,
        name: str,
        action: Callable[[StateT], StateT],
        *,
        driver: str = "process",
    ) -> Self:
        """Run a synchronous data step through the existing parallel service.

        Args:
            name: Stable workflow step identifier.
            action: Picklable callback receiving only serializable state.
            driver: Process for CPU work or thread for blocking I/O.

        Returns:
            This workflow builder.
        """
        ...

    def map(
        self,
        runs: Iterable[tuple[str, StateT]] | AsyncIterable[tuple[str, StateT]],
    ) -> AsyncIterator[tuple[str, StateT]]:
        """Run a lazy collection of independent durable workflow threads.

        Args:
            runs: Thread identifiers paired with their initial state.

        Yields:
            Thread identifiers paired with their resulting state.
        """
        ...

    async def batch(self, runs: Mapping[str, StateT]) -> dict[str, StateT]:
        """Collect bounded workflow processing while preserving thread names.

        Args:
            runs: Independent thread identifiers and initial state.

        Returns:
            Results keyed by their execution thread.
        """
        ...

    def pause_before(self, *names: str) -> Self:
        """Pause before selected steps using native interrupt checkpoints.

        Args:
            names: Stable identifiers of steps requiring a pause.

        Returns:
            This workflow builder.
        """
        ...

    async def run(self, data: StateT, *, thread_id: str) -> StateT:
        """Start a saved run with application state.

        Args:
            data: Initial state or updates for a new run.
            thread_id: Stable application-owned execution identifier.

        Returns:
            State reached before completion or a configured pause.
        """
        ...

    async def resume(self, *, thread_id: str) -> StateT:
        """Resume a saved thread without restarting completed steps.

        Args:
            thread_id: Previously started execution identifier.

        Returns:
            State reached by the resumed execution.
        """
        ...

    async def forget(self, *, thread_id: str) -> None:
        """Delete this workflow's selected durable thread.

        Args:
            thread_id: Authorized application-owned execution identifier.

        Notes:
            Stop active executions before deleting their checkpoints.
        """
        ...

    async def state(self, *, thread_id: str) -> WorkflowState[StateT]:
        """Read a checkpoint projection without exposing engine state objects.

        Args:
            thread_id: Application-owned execution identifier.

        Returns:
            Saved application fields and pending step names.
        """
        ...

    def stream(
        self, data: StateT, *, thread_id: str
    ) -> AsyncIterator[tuple[str, StateT]]:
        """Yield application state updates as durable nodes complete.

        Args:
            data: Initial application state.
            thread_id: Stable execution identifier.

        Yields:
            Node identifiers and their application state updates.
        """
        ...

    def events(
        self, data: StateT, *, thread_id: str
    ) -> AsyncGenerator[dict[str, object], None]:
        """Yield explicit application events from running workflow steps.

        Args:
            data: Initial application state.
            thread_id: Stable execution identifier.

        Yields:
            Public events published by application callbacks through emit.
        """
        ...


__all__ = ["Workflow"]
