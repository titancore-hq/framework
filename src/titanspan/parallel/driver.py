"""Delegate parallel execution to native thread and process pools.

Process workers use spawn and create their own application resources.
"""

from asyncio import gather, get_running_loop, to_thread
from collections.abc import Mapping, Sequence
from concurrent.futures import Executor, ProcessPoolExecutor, ThreadPoolExecutor
from contextvars import copy_context
from functools import partial
from multiprocessing import get_context
from typing import overload

from titanspan.contracts.parallel.driver import Driver as ExecutorDriverContract
from titanspan.contracts.parallel.types import Task


class ExecutorDriver(ExecutorDriverContract):
    """Own one lazy native executor.

    Shutdown waits for running jobs and cancels work that has not started.
    """

    def __init__(self, name: str, workers: int | None = None) -> None:
        """Configure a supported native executor.

        Args:
            name: Process for CPU work or thread for blocking I/O.
            workers: Native maximum worker count or the library default.
        """
        if name not in {"process", "thread"}:
            message = "Parallel drivers must be process or thread."
            raise ValueError(message)
        if workers is not None and (isinstance(workers, bool) or workers < 1):
            message = "Parallel workers must be a positive integer."
            raise ValueError(message)
        self._name = name
        self._workers = workers
        self._executor: Executor | None = None
        self._closed = False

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
        """Execute callbacks through the selected native pool.

        Args:
            tasks: Named or ordered synchronous callbacks.

        Returns:
            Results preserving input keys or ordering.
        """
        if self._closed:
            message = "Parallel driver is closed."
            raise RuntimeError(message)
        names = list(tasks) if isinstance(tasks, Mapping) else None
        callbacks = (
            list(tasks.values()) if isinstance(tasks, Mapping) else list(tasks)
        )
        if not all(callable(callback) for callback in callbacks):
            message = "Parallel tasks must be callable."
            raise TypeError(message)
        if not callbacks:
            return {} if names is not None else []
        if self._executor is None:
            self._executor = (
                ProcessPoolExecutor(
                    max_workers=self._workers, mp_context=get_context("spawn")
                )
                if self._name == "process"
                else ThreadPoolExecutor(max_workers=self._workers)
            )
        loop = get_running_loop()
        futures = [
            loop.run_in_executor(
                self._executor,
                partial(copy_context().run, callback)
                if self._name == "thread"
                else callback,
            )
            for callback in callbacks
        ]
        # Await every submitted job, including after one raises or is cancelled.
        try:
            results = [await future for future in futures]
        finally:
            await gather(*futures, return_exceptions=True)
        return (
            dict(zip(names, results, strict=True))
            if names is not None
            else results
        )

    async def close(self) -> None:
        """Drain running jobs and release native workers.

        Repeated cleanup never starts an unused executor.
        """
        if self._closed:
            return
        self._closed = True
        if self._executor is not None:
            await to_thread(
                self._executor.shutdown, wait=True, cancel_futures=True
            )


__all__ = ["ExecutorDriver"]
