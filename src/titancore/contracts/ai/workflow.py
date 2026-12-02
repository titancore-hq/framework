"""Define the public AI workflow contract.

Framework implementations retain execution and lifecycle ownership.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Iterable, Mapping

    from titancore.contracts.ai.types import WorkflowStep
    from titancore.contracts.ai.workflow_state import WorkflowState


class Workflow[StateT](Protocol):
    """Define the public AI workflow boundary.

    Implementations compose existing framework services.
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
        self, runs: Iterable[tuple[str, StateT]]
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

    async def state(self, *, thread_id: str) -> WorkflowState[StateT]:
        """Read a checkpoint projection without exposing engine state objects.

        Args:
            thread_id: Application-owned execution identifier.

        Returns:
            Saved application fields and pending step names.
        """
        ...


__all__ = ["Workflow"]
