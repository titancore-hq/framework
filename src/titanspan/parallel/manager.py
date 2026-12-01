"""Resolve native executor drivers for application work.

The application provider owns every lazily created executor.
"""

from collections.abc import Mapping, Sequence
from typing import overload

from titanspan.contracts.parallel.manager import (
    ParallelManager as ParallelManagerContract,
)
from titanspan.contracts.parallel.types import Task
from titanspan.parallel.driver import ExecutorDriver


class ParallelManager(ParallelManagerContract):
    """Run CPU work in processes and blocking I/O in threads.

    Drivers are cached until application shutdown.
    """

    def __init__(
        self, driver: str = "process", *, workers: int | None = None
    ) -> None:
        """Select the default executor configuration.

        Args:
            driver: Default native backend.
            workers: Maximum worker count for each resolved backend.
        """
        self._default = driver
        self._workers = workers
        self._drivers: dict[str, ExecutorDriver] = {}
        self._closed = False

    def driver(self, name: str | None = None) -> ExecutorDriver:
        """Resolve a named native executor adapter.

        Args:
            name: Backend name or the configured default.

        Returns:
            Application-owned executor driver.
        """
        if self._closed:
            message = "Parallel manager is closed."
            raise RuntimeError(message)
        selected = self._default if name is None else name
        if selected not in self._drivers:
            self._drivers[selected] = ExecutorDriver(selected, self._workers)
        return self._drivers[selected]

    @overload
    async def run[T](self, tasks: Mapping[str, Task[T]]) -> dict[str, T]:
        """Execute named jobs while retaining their keys.

        Args:
            tasks: Named callbacks.

        Returns:
            Results keyed by input name.
        """

    @overload
    async def run[T](self, tasks: Sequence[Task[T]]) -> list[T]:
        """Execute jobs while retaining input ordering.

        Args:
            tasks: Ordered callbacks.

        Returns:
            Results in input order.
        """

    async def run[T](
        self,
        tasks: Mapping[str, Task[T]] | Sequence[Task[T]],
    ) -> dict[str, T] | list[T]:
        """Run callbacks using the configured default driver.

        Args:
            tasks: Named or ordered synchronous callbacks.

        Returns:
            Ordered or named job results.
        """
        return await self.driver().run(tasks)

    async def close(self) -> None:
        """Close all resolved executors even when one fails.

        Pool ownership ends with the application's lifecycle.
        """
        self._closed = True
        failures: list[Exception] = []
        for driver in self._drivers.values():
            try:
                await driver.close()
            except Exception as error:
                failures.append(error)
        if failures:
            msg = "Parallel cleanup failed."
            raise ExceptionGroup(msg, failures)


__all__ = ["ParallelManager"]
