"""Expose a workflow checkpoint without native engine objects.

Missing threads have no values and are not completed runs.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class WorkflowState[StateT]:
    """Describe saved application fields and pending step names.

    Attributes:
        values: Saved state or None for a thread that has not started.
        pending: Names of steps still scheduled by the engine.
    """

    values: StateT | None
    pending: tuple[str, ...]

    @property
    def completed(self) -> bool:
        """Determine whether a saved run has no pending steps.

        Returns:
            True for a completed existing workflow thread.
        """
        return self.values is not None and not self.pending


__all__ = ["WorkflowState"]
