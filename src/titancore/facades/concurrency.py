"""Expose the application concurrency facade.

The current application owns the selected service.
"""

from collections.abc import Mapping, Sequence
from typing import overload

from titancore.contracts.concurrency import ConcurrencyManager
from titancore.contracts.concurrency.types import Job
from titancore.facades.app import App


class Concurrency:
    """Forward work to the application-owned concurrency service.

    Public operations retain native cancellation and error semantics.
    """

    @classmethod
    async def manager(cls) -> ConcurrencyManager:
        """Resolve the current application manager.

        Returns:
            Application-owned service.
        """
        return await App.get(ConcurrencyManager)

    @overload
    @classmethod
    async def run[T](cls, tasks: Mapping[str, Job[T]]) -> dict[str, T]:
        """Execute named jobs while retaining their keys.

        Args:
            tasks: Named callbacks.

        Returns:
            Results keyed by input name.
        """

    @overload
    @classmethod
    async def run[T](cls, tasks: Sequence[Job[T]]) -> list[T]:
        """Execute jobs while retaining input ordering.

        Args:
            tasks: Ordered callbacks.

        Returns:
            Results in input order.
        """

    @classmethod
    async def run[T](
        cls,
        tasks: Mapping[str, Job[T]] | Sequence[Job[T]],
    ) -> dict[str, T] | list[T]:
        """Execute callbacks through the active application service.

        Args:
            tasks: Named or ordered jobs.

        Returns:
            Results preserving input structure.
        """
        return await (await cls.manager()).run(tasks)


__all__ = ["Concurrency"]
