"""Exercise worker and transport admission against a real Redis backlog.

Taskiq owns execution slots and Redis owns the unclaimed backlog.
"""

import asyncio
from typing import TYPE_CHECKING, cast

import pytest
from redis.asyncio import Redis

from titancore import Application
from titancore.concurrency import ConcurrencyServiceProvider
from titancore.config import Repository
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.queue import Job, QueueManager, QueueServiceProvider

if TYPE_CHECKING:
    from collections.abc import Awaitable

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_redis_pending_deliveries_respect_worker_capacity(
    redis_url: str, queue_name: str
) -> None:
    """Keep excess deliveries in the stream rather than inside the worker.

    Args:
        redis_url: Real disposable Redis service.
        queue_name: Owned test namespace.
    """
    started = asyncio.Queue[None]()
    release = asyncio.Event()

    class BlockedJob(Job):
        """Hold the native execution slot until the test allows completion.

        No timing assumption is needed for the running jobs.
        """

        async def handle(self, payload: dict[str, object]) -> object:
            """Wait at the controlled execution boundary and return the input.

            Args:
                payload: Values supplied through the queue.
            """
            await started.put(None)
            await release.wait()
            return payload

    slots = 2
    backlog = 32
    application = Application()
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("queue.url", redis_url)
    config.set("queue.name", queue_name)
    config.set("queue.concurrency", slots)
    config.set("queue.jobs", [BlockedJob])
    application.bind(BlockedJob)
    application.register(
        ConcurrencyServiceProvider(),
        QueueServiceProvider(),
    )
    # Redis forwards unknown keyword options at its typed client boundary.
    client = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
        redis_url
    )
    async with application, client:
        manager = await application.get(QueueManager)
        jobs = [
            await manager.dispatch(BlockedJob, {"number": number})
            for number in range(backlog)
        ]
        stop = asyncio.Event()
        worker = asyncio.create_task(manager.work(stop))
        try:
            for _ in range(slots):
                await asyncio.wait_for(started.get(), 10)
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(started.get(), 0.1)
            # The async client narrows the native Redis sync/async command type.
            pending = await cast(
                "Awaitable[dict[str, int]]",
                client.xpending(queue_name, queue_name + ":workers"),
            )
            assert slots <= pending["pending"] <= 2 * slots
            release.set()
            results = await asyncio.gather(*(job.wait(10) for job in jobs))
            assert results == [{"number": number} for number in range(backlog)]
        finally:
            release.set()
            stop.set()
            await asyncio.wait_for(worker, 10)
