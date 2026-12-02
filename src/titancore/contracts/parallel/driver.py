"""Define the native parallel application boundary.

The framework delegates scheduling and execution to Python.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, overload

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from titancore.contracts.parallel.types import Task


class Driver(Protocol):
    """Describe supported parallel operations.

    Providers own concrete service composition.
    """

    @overload
    async def run[T](self, tasks: Mapping[str, Task[T]]) -> dict[str, T]:
        """Execute named jobs while retaining their keys.

        Args:
            tasks: Named callbacks.

        Returns:
            Results keyed by input name.
        """
        ...

    @overload
    async def run[T](self, tasks: Sequence[Task[T]]) -> list[T]:
        """Execute jobs while retaining input ordering.

        Args:
            tasks: Ordered callbacks.

        Returns:
            Results in input order.
        """
        ...

    async def close(self) -> None:
        """Drain running jobs and release native workers.

        Repeated cleanup never starts an unused executor.
        """
        ...


__all__ = ["Driver"]
