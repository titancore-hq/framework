"""Verify that an owned worker process can die during native job recovery.

Real Redis Streams hold the backlog independently of each process.
"""

import asyncio
import sys
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from time import monotonic
from typing import cast

import pytest
from redis.asyncio import Redis
from tests.fixtures.queue_job import QueueJob

from titancore import Application
from titancore.concurrency import ConcurrencyServiceProvider
from titancore.config import Repository
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.queue import QueueManager, QueueServiceProvider

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


@asynccontextmanager
async def worker_process(
    redis_url: str, queue_name: str, mode: str = "recovery"
) -> AsyncGenerator[asyncio.subprocess.Process]:
    """Own a real worker and ensure it cannot outlive the test.

    Args:
        redis_url: Real disposable Redis service.
        queue_name: Owned test namespace.
        mode: Full worker or native claim suspension.

    Yields:
        Configured worker subprocess.
    """
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "tests.fixtures.queue_worker",
        redis_url,
        queue_name,
        mode,
        stdout=asyncio.subprocess.PIPE,
    )
    try:
        yield process
    finally:
        if process.returncode is None:
            process.kill()
        await asyncio.wait_for(process.wait(), 10)


async def kill_after_start(process: asyncio.subprocess.Process) -> None:
    """Terminate the worker without allowing it to acknowledge the job.

    Args:
        process: Subprocess created exclusively for this test.
    """
    assert process.stdout is not None
    started = await asyncio.wait_for(process.stdout.readline(), 15)
    if started == b"READY\n":
        started = await asyncio.wait_for(process.stdout.readline(), 15)
    assert started == b"STARTED\n"
    process.kill()
    await asyncio.wait_for(process.wait(), 10)
    assert process.returncode != 0


async def test_recover_after_worker_death_during_native_claim(
    redis_url: str,
    queue_name: str,
    record_property: Callable[[str, float], None],
) -> None:
    """Recover a pending job even after the claimant also dies.

    Args:
        redis_url: Real disposable Redis service.
        queue_name: Owned test namespace.
        record_property: Store test-specific recovery measurements.
    """
    application = Application()
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("queue.url", redis_url)
    config.set("queue.name", queue_name)
    config.set("queue.jobs", [QueueJob])
    application.bind(QueueJob)
    application.register(
        ConcurrencyServiceProvider(),
        QueueServiceProvider(),
    )
    # Redis forwards unknown keyword options at its typed client boundary.
    client = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
        redis_url
    )
    async with application, client as redis:
        manager = await application.get(QueueManager)
        receipt = await manager.dispatch(QueueJob, {"observe_start": True})
        async with worker_process(redis_url, queue_name) as first:
            await kill_after_start(first)
        async with worker_process(redis_url, queue_name, "claim") as claimant:
            await kill_after_start(claimant)
        started = monotonic()
        lock = f"autoclaim:{queue_name}:workers:{queue_name}"
        assert await redis.pttl(lock) > 0
        count = 24
        backlog = [
            await manager.dispatch(QueueJob, {"number": number})
            for number in range(count)
        ]
        async with worker_process(redis_url, queue_name):
            results = await asyncio.gather(
                receipt.wait(seconds=15),
                *(job.wait(seconds=15) for job in backlog),
            )
            record_property("local_recovery_seconds", monotonic() - started)
        assert results[0] == {"observe_start": True}
        assert results[1:] == [{"number": number} for number in range(count)]
