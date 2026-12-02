"""Verify bounded AI data processing reuses framework concurrency.

Input iteration and active callbacks stay within the configured batch size.
"""

import asyncio
from collections.abc import AsyncIterator, Iterator

import pytest

from titancore.ai.processing.batch import map_batches
from titancore.concurrency import ConcurrencyManager

pytestmark = [pytest.mark.unit, pytest.mark.anyio]
CAPACITY = 2
ITEMS = 5


async def test_batch_mapping_limits_input_and_execution() -> None:
    """Consume a large iterable incrementally with ordered results.

    A bounded chunk contains all active jobs before more input is consumed.
    """
    consumed = 0
    active = 0
    peak = 0

    def values() -> Iterator[int]:
        """Record exactly how much input the processing layer has read.

        Yields:
            The next input integer.
        """
        nonlocal consumed
        for value in range(ITEMS):
            consumed += 1
            yield value

    async def work(value: int) -> int:
        """Yield control while tracking callback overlap.

        Args:
            value: Input integer.

        Returns:
            The transformed value.
        """
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0)
            return value * 2
        finally:
            active -= 1

    results = map_batches(values(), work, ConcurrencyManager(), CAPACITY)
    first = await anext(results)
    assert first == 0
    assert consumed == CAPACITY
    assert peak == CAPACITY
    assert [first, *[item async for item in results]] == [0, 2, 4, 6, 8]
    assert consumed == ITEMS


async def test_async_input_stream_is_bounded() -> None:
    """Apply backpressure to asynchronous database or data-source iterators.

    Partial final batches retain the original result order.
    """
    consumed = 0

    async def values() -> AsyncIterator[int]:
        """Yield values asynchronously while tracking input consumption.

        Yields:
            The next input integer.
        """
        nonlocal consumed
        for value in range(ITEMS):
            consumed += 1
            yield value

    async def identity(value: int) -> int:
        """Return the supplied value through the native task group.

        Args:
            value: Current input value.

        Returns:
            The same value.
        """
        return value

    results = map_batches(values(), identity, ConcurrencyManager(), CAPACITY)
    assert await anext(results) == 0
    assert consumed == CAPACITY
    assert [item async for item in results] == [1, 2, 3, 4]


@pytest.mark.parametrize("limit", [0, -1])
async def test_invalid_batch_size_fails_before_input(limit: int) -> None:
    """Reject nonpositive sizes before scheduling callbacks.

    Args:
        limit: Invalid capacity supplied by an untyped caller.
    """

    async def identity(value: int) -> int:
        """Return the input when a valid batch is scheduled.

        Args:
            value: Current input value.

        Returns:
            The same value.
        """
        return value

    with pytest.raises(ValueError, match="positive"):
        await anext(map_batches([1], identity, ConcurrencyManager(), limit))
