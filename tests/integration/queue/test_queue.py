"""Verify durable delivery through native Redis Streams.

Tests use isolated namespaces and registered application job classes.
"""

import asyncio
from typing import cast

import pytest

from titancore import Application
from titancore.concurrency import ConcurrencyServiceProvider
from titancore.config import Repository
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.queue import Job, QueueManager, QueueServiceProvider

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


class EchoJob(Job):
    """Return a JSON payload from a worker-resolved application job.

    The canonical container constructs this class.
    """

    async def handle(self, payload: dict[str, object]) -> object:
        """Complete an application-owned job.

        Args:
            payload: JSON-safe dispatch data.

        Returns:
            The supplied data.
        """
        return payload


async def test_delivery_and_result(redis_url: str, queue_name: str) -> None:
    """Execute a dispatched job and read its finite-lived result.

    Args:
        redis_url: Real disposable Redis service.
        queue_name: Owned test namespace.
    """
    application = Application()
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("queue.url", redis_url)
    config.set("queue.name", queue_name)
    config.set("queue.result_ttl", 1)
    config.set("queue.jobs", [EchoJob])
    application.bind(EchoJob)
    application.register(
        ConcurrencyServiceProvider(),
        QueueServiceProvider(),
    )
    async with application:
        manager = await application.get(QueueManager)
        with pytest.raises(ValueError, match="Invalid queue job ID"):
            manager.result("foreign:results:job")
        receipt = await manager.dispatch(EchoJob, {"value": "hello"})
        stop = asyncio.Event()
        worker = asyncio.create_task(manager.work(stop))
        try:
            assert await receipt.wait(seconds=10) == {"value": "hello"}
            reopened = manager.result(receipt.id)
            await asyncio.sleep(1.05)
            assert not await reopened.is_ready()
        finally:
            stop.set()
            await asyncio.wait_for(worker, 10)
        await manager.close()
        with pytest.raises(RuntimeError, match="closed"):
            manager.result(receipt.id)
