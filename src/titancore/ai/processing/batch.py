"""Compose bounded input batches with framework concurrency.

Native batching keeps unscheduled input out of the execution task group.
"""

from collections.abc import (
    AsyncIterable,
    AsyncIterator,
    Awaitable,
    Callable,
    Iterable,
)
from functools import partial
from itertools import batched

from titancore.contracts.concurrency import ConcurrencyManager


async def map_batches[InputT, OutputT](
    values: Iterable[InputT] | AsyncIterable[InputT],
    callback: Callable[[InputT], Awaitable[OutputT]],
    concurrency: ConcurrencyManager,
    limit: int,
) -> AsyncIterator[OutputT]:
    """Run bounded chunks while preserving input order.

    Args:
        values: Lazy application input sequence.
        callback: Asynchronous operation for each value.
        concurrency: Existing framework concurrency service.
        limit: Maximum inputs scheduled in each native task group.

    Yields:
        Completed results in their input order.
    """
    async for chunk in _chunks(values, limit):
        results = await concurrency.run(
            [partial(callback, item) for item in chunk]
        )
        for result in results:
            yield result


async def _chunks[InputT](
    values: Iterable[InputT] | AsyncIterable[InputT], limit: int
) -> AsyncIterator[tuple[InputT, ...]]:
    """Batch borrowed sync or async inputs without creating worker tasks.

    Args:
        values: Input stream owned by its caller.
        limit: Maximum values read before yielding a chunk.

    Yields:
        Bounded input chunks for the existing concurrency service.
    """
    if limit < 1:
        message = "AI batch size must be a positive integer."
        raise ValueError(message)
    if isinstance(values, AsyncIterable):
        pending: list[InputT] = []
        async for item in values:
            pending.append(item)
            if len(pending) == limit:
                yield tuple(pending)
                pending.clear()
        if pending:
            yield tuple(pending)
    else:
        for chunk in batched(values, limit):
            yield chunk


__all__: list[str] = []
