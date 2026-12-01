"""Expose the application parallel facade.

The current application owns the selected service.
"""

from collections.abc import Mapping, Sequence
from typing import overload

from titanspan.contracts.parallel import Driver, ParallelManager
from titanspan.contracts.parallel.types import Task
from titanspan.facades.app import App


class Parallel:
    """Forward work to the application-owned parallel service.

    Public operations retain native cancellation and error semantics.
    """

    @classmethod
    async def manager(cls) -> ParallelManager:
        """Resolve the current application manager.

        Returns:
            Application-owned service.
        """
        return await App.get(ParallelManager)

    @classmethod
    async def driver(cls, name: str | None = None) -> Driver:
        """Select a configured executor backend.

        Args:
            name: Process or thread, or the configured default.

        Returns:
            Application-owned executor adapter.
        """
        return (await cls.manager()).driver(name)

    @overload
    @classmethod
    async def run[T](cls, tasks: Mapping[str, Task[T]]) -> dict[str, T]:
        """Execute named jobs while retaining their keys.

        Args:
            tasks: Named callbacks.

        Returns:
            Results keyed by input name.
        """

    @overload
    @classmethod
    async def run[T](cls, tasks: Sequence[Task[T]]) -> list[T]:
        """Execute jobs while retaining input ordering.

        Args:
            tasks: Ordered callbacks.

        Returns:
            Results in input order.
        """

    @classmethod
    async def run[T](
        cls,
        tasks: Mapping[str, Task[T]] | Sequence[Task[T]],
    ) -> dict[str, T] | list[T]:
        """Execute callbacks through the active application service.

        Args:
            tasks: Named or ordered jobs.

        Returns:
            Results preserving input structure.
        """
        return await (await cls.manager()).run(tasks)


__all__ = ["Parallel"]
