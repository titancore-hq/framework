"""Run independent jobs through native asyncio structured concurrency.

Synchronous I/O callbacks use asyncio's thread adapter.
"""

import inspect
from asyncio import TaskGroup
from collections.abc import Awaitable, Mapping, Sequence
from typing import cast, overload

from titanspan.contracts.concurrency.manager import (
    ConcurrencyManager as ConcurrencyManagerContract,
)
from titanspan.contracts.concurrency.types import Job
from titanspan.parallel.driver import ExecutorDriver


class ConcurrencyManager(ConcurrencyManagerContract):
    """Await a group of independent application jobs.

    TaskGroup owns cancellation and propagates grouped failures.
    """

    @overload
    async def run[T](self, tasks: Mapping[str, Job[T]]) -> dict[str, T]:
        """Execute named jobs while retaining their keys.

        Args:
            tasks: Named callbacks.

        Returns:
            Results keyed by input name.
        """

    @overload
    async def run[T](self, tasks: Sequence[Job[T]]) -> list[T]:
        """Execute jobs while retaining input ordering.

        Args:
            tasks: Ordered callbacks.

        Returns:
            Results in input order.
        """

    async def run[T](
        self,
        tasks: Mapping[str, Job[T]] | Sequence[Job[T]],
    ) -> dict[str, T] | list[T]:
        """Run independent jobs and await their completion.

        Args:
            tasks: Named or ordered callbacks. Sync callbacks run in threads.

        Returns:
            Results preserving input names or ordering.
        """
        names = list(tasks) if isinstance(tasks, Mapping) else None
        callbacks = (
            list(tasks.values()) if isinstance(tasks, Mapping) else list(tasks)
        )
        if not all(callable(callback) for callback in callbacks):
            message = "Concurrency jobs must be callable."
            raise TypeError(message)
        threads = ExecutorDriver("thread")
        try:
            # TaskGroup cancels siblings; executor cleanup drains native I/O.
            async with TaskGroup() as group:
                pending = [
                    group.create_task(_invoke(callback, threads))
                    for callback in callbacks
                ]
        finally:
            await threads.close()
        results = [task.result() for task in pending]
        return (
            dict(zip(names, results, strict=True))
            if names is not None
            else results
        )


async def _invoke[T](callback: Job[T], threads: ExecutorDriver) -> T:
    """Invoke a job and await its result when required.

    Args:
        callback: An asynchronous job or synchronous I/O job.
        threads: Native thread driver owned by this invocation.

    Returns:
        Completed job result.
    """
    result = (
        callback()
        if inspect.iscoroutinefunction(callback)
        else (await threads.run([callback]))[0]
    )
    if inspect.isawaitable(result):
        return await cast("Awaitable[T]", result)
    return cast("T", result)


__all__ = ["ConcurrencyManager"]
