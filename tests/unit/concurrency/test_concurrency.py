"""Verify native asynchronous concurrency behavior.

Independent callbacks overlap while results preserve input ordering.
"""

import asyncio
import threading
from typing import TYPE_CHECKING, cast

import pytest

from titanspan.concurrency import ConcurrencyManager

if TYPE_CHECKING:
    from titanspan.contracts.concurrency.types import Job

pytestmark = [pytest.mark.unit, pytest.mark.anyio]
JOB_COUNT = 2


async def test_concurrent_callbacks() -> None:
    """Run asynchronous callbacks concurrently.

    Both callbacks must start before either can finish.
    """
    ready = asyncio.Event()
    count = 0

    async def callback() -> int:
        """Signal participation before waiting for its peer.

        Returns:
            Number of callbacks that started.
        """
        nonlocal count
        count += 1
        if count == JOB_COUNT:
            ready.set()
        await asyncio.wait_for(ready.wait(), timeout=2)
        return count

    result = await ConcurrencyManager().run([callback, callback])
    assert result == [2, 2]


async def test_failures_cancel_async_siblings() -> None:
    """Cancel pending async siblings when a job fails.

    The native task group waits for cancellation cleanup.
    """
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def waiting() -> int:
        """Wait for cancellation after reporting that the task started.

        Returns:
            An unreachable value if the task is interrupted as expected.
        """
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()
        return 1

    async def failing() -> int:
        """Fail after its sibling starts.

        Raises:
            ValueError: The expected task failure.
        """
        await started.wait()
        message = "job failed"
        raise ValueError(message)

    with pytest.raises(ExceptionGroup, match="TaskGroup"):
        await ConcurrencyManager().run([waiting, failing])
    assert cancelled.is_set()


async def test_empty_and_sync_jobs() -> None:
    """Run synchronous I/O jobs and preserve empty input shape.

    Async result objects returned by sync callbacks are awaited too.
    """
    manager = ConcurrencyManager()
    assert await manager.run([]) == []
    assert await manager.run({}) == {}
    future: asyncio.Future[int] = asyncio.get_running_loop().create_future()
    future.set_result(4)
    assert await manager.run({"value": lambda: future}) == {"value": 4}


async def test_invalid_jobs_are_rejected() -> None:
    """Reject invalid inputs before starting any jobs.

    Runtime validation also protects untyped application callers.
    """
    with pytest.raises(TypeError, match="callable"):
        await ConcurrencyManager().run(cast("list[Job[int]]", [None]))


async def test_cancelled_run_drains_blocking_callback() -> None:
    """Wait for a running native callback before cancellation completes.

    Events synchronize the worker so no timing threshold is required.
    """
    started = threading.Event()
    release = threading.Event()
    finished = threading.Event()

    def callback() -> int:
        """Wait for explicit release and report completion.

        Returns:
            The completed job's value.
        """
        started.set()
        try:
            assert release.wait(timeout=5)
        finally:
            finished.set()
        return 1

    task = asyncio.create_task(ConcurrencyManager().run([callback]))
    try:
        assert await asyncio.to_thread(started.wait, 5)
        task.cancel()
        await asyncio.sleep(0)
        assert not task.done()
    finally:
        release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert finished.is_set()
