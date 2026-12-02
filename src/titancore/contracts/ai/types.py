"""Define application callbacks accepted by AI workflows.

The execution engine owns scheduling and persistence.
"""

from collections.abc import Awaitable, Callable

type WorkflowStep[StateT] = Callable[[StateT], StateT | Awaitable[StateT]]

__all__ = ["WorkflowStep"]
