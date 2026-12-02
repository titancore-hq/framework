"""Define the native concurrency application boundary.

The framework delegates scheduling and execution to Python.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, overload

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from titancore.contracts.concurrency.types import Job


class ConcurrencyManager(Protocol):
    """Describe supported concurrency operations.

    Providers own concrete service composition.
    """

    @overload
    async def run[T](self, tasks: Mapping[str, Job[T]]) -> dict[str, T]:
        """Execute named jobs while retaining their keys.

        Args:
            tasks: Named callbacks.

        Returns:
            Results keyed by input name.
        """
        ...

    @overload
    async def run[T](self, tasks: Sequence[Job[T]]) -> list[T]:
        """Execute jobs while retaining input ordering.

        Args:
            tasks: Ordered callbacks.

        Returns:
            Results in input order.
        """
        ...


__all__ = ["ConcurrencyManager"]
