"""Describe the read-only projection of a saved workflow.

Native checkpoint objects remain inside the execution adapter.
"""

from typing import Protocol


class WorkflowState[StateT](Protocol):
    """Inspect saved fields and pending steps.

    Missing threads have no saved values.
    """

    @property
    def values(self) -> StateT | None:
        """Read saved application fields.

        Returns:
            State or None for a thread that has not started.
        """
        ...

    @property
    def pending(self) -> tuple[str, ...]:
        """Read scheduled step names.

        Returns:
            Stable identifiers of unfinished steps.
        """
        ...

    @property
    def completed(self) -> bool:
        """Determine whether an existing thread has finished.

        Returns:
            True for a saved thread with no pending steps.
        """
        ...


__all__ = ["WorkflowState"]
