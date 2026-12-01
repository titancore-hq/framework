"""Define the native parallel application boundary.

The framework delegates scheduling and execution to Python.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, overload

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from titanspan.contracts.parallel.driver import Driver as ExecutorDriver
    from titanspan.contracts.parallel.types import Task


class ParallelManager(Protocol):
    """Describe supported parallel operations.

    Providers own concrete service composition.
    """

    def driver(self, name: str | None = None) -> ExecutorDriver:
        """Resolve a named native executor adapter.

        Args:
            name: Backend name or the configured default.

        Returns:
            Application-owned executor driver.
        """
        ...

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
        """Close all resolved executors even when one fails.

        Pool ownership ends with the application's lifecycle.
        """
        ...


__all__ = ["ParallelManager"]
