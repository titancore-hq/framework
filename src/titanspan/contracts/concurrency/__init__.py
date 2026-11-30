"""Define structured concurrent execution contracts over AnyIO.

Task creation, cancellation, and task-group cleanup remain native behavior.
"""

from collections.abc import Awaitable, Callable
from typing import Protocol, runtime_checkable


@runtime_checkable
class ConcurrentExecutor(Protocol):
    """Describe bounded execution of independent awaitable operations.

    Results retain input order and cancellation follows AnyIO semantics.
    """

    async def run[ResultT](
        self,
        *operations: Callable[[], Awaitable[ResultT]],
        limit: int | None = None,
    ) -> list[ResultT]:
        """Run operations concurrently while retaining their input order.

        Args:
            *operations: Zero-argument asynchronous operations.
            limit: Optional maximum number of active operations.

        Returns:
            Results ordered like the input operations.
        """
        ...


__all__ = ["ConcurrentExecutor"]
