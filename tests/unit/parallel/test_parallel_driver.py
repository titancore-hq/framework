"""Verify native thread execution and executor ownership.

Application context is copied independently for each thread job.
"""

import threading
from contextvars import ContextVar
from functools import partial
from typing import TYPE_CHECKING, cast

import pytest

from titanspan.parallel import ParallelManager
from titanspan.parallel.driver import ExecutorDriver

if TYPE_CHECKING:
    from titanspan.contracts.parallel.types import Task

pytestmark = [pytest.mark.unit, pytest.mark.anyio]
WORKERS = 2


async def test_thread_jobs_overlap_and_copy_context() -> None:
    """Execute two blocking callbacks on distinct native threads.

    The barrier requires both workers to be active simultaneously.
    """
    context: ContextVar[str] = ContextVar("thread-test", default="missing")
    token = context.set("application")
    barrier = threading.Barrier(WORKERS)

    def job() -> tuple[int, str]:
        """Read copied context after synchronizing with the other worker.

        Returns:
            Thread identifier and its inherited context value.
        """
        barrier.wait(timeout=5)
        return threading.get_ident(), context.get()

    driver = ExecutorDriver("thread", workers=WORKERS)
    try:
        results = await driver.run({"first": job, "second": job})
        assert list(results) == ["first", "second"]
        assert len({item[0] for item in results.values()}) == WORKERS
        assert all(item[1] == "application" for item in results.values())
        assert await driver.run([]) == []
        assert await driver.run({}) == {}
    finally:
        context.reset(token)
        await driver.close()
    await driver.close()
    with pytest.raises(RuntimeError, match="closed"):
        await driver.run([])


@pytest.mark.parametrize("name", ["invalid", "asyncio"])
def test_invalid_parallel_driver(name: str) -> None:
    """Reject backends outside the implemented native executors.

    Args:
        name: Unsupported driver name.
    """
    with pytest.raises(ValueError, match="process or thread"):
        ExecutorDriver(name)


@pytest.mark.parametrize("workers", [0, -1, True])
def test_invalid_worker_count(workers: int) -> None:
    """Reject invalid native worker limits.

    Args:
        workers: Unsupported worker count.
    """
    with pytest.raises(ValueError, match="positive integer"):
        ExecutorDriver("thread", workers)


async def test_manager_caches_and_closes_drivers() -> None:
    """Resolve a configured backend and release it at shutdown.

    Unused process pools are never started by cleanup.
    """
    manager = ParallelManager("thread", workers=WORKERS)
    assert manager.driver() is manager.driver("thread")
    assert await manager.run([partial(pow, 2, 3)]) == [8]
    assert manager.driver("process") is manager.driver("process")
    await manager.close()
    await manager.close()
    with pytest.raises(RuntimeError, match="closed"):
        manager.driver()


async def test_invalid_callbacks_do_not_start_pool() -> None:
    """Reject invalid callback values before creating a native pool.

    The unused driver still closes normally.
    """
    driver = ExecutorDriver("thread")
    try:
        with pytest.raises(TypeError, match="callable"):
            await driver.run(cast("list[Task[int]]", [None]))
    finally:
        await driver.close()


async def test_cleanup_attempts_all_drivers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Close every resolved driver when one shutdown fails.

    The caller receives all cleanup errors after later resources are released.
    """
    manager = ParallelManager("thread")
    first = manager.driver("thread")
    second = manager.driver("process")
    visited: list[ExecutorDriver] = []

    async def close(driver: ExecutorDriver) -> None:
        """Record cleanup and fail only for the first driver.

        Args:
            driver: Driver whose cleanup is being attempted.
        """
        visited.append(driver)
        if driver is first:
            message = "shutdown failed"
            raise RuntimeError(message)

    monkeypatch.setattr(ExecutorDriver, "close", close)
    with pytest.raises(ExceptionGroup, match="Parallel cleanup"):
        await manager.close()
    assert visited == [first, second]
