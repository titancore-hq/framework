"""Execute async operations with an AnyIO task group.

Structured cancellation remains native to AnyIO.
"""

from collections.abc import Awaitable, Callable
from typing import TypeVar

from anyio import create_task_group

T = TypeVar("T")


class Concurrent:
    """Run independent asynchronous operations.

    Results retain the input order.
    """

    @staticmethod
    async def run(*operations: Callable[[], Awaitable[T]]) -> list[T]:
        """Run operations and return their results in order.

        Failure cancels siblings and propagates through the task group.
        """
        results: dict[int, T] = {}

        async def execute(
            index: int, operation: Callable[[], Awaitable[T]]
        ) -> None:
            """Record one native task's result.

            Each task writes a distinct result slot.
            """
            results[index] = await operation()

        async with create_task_group() as tasks:
            for index, operation in enumerate(operations):
                tasks.start_soon(execute, index, operation)
        return [results[index] for index in range(len(operations))]
