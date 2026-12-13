"""Verify the configured retry delay against a real Redis worker.

Redis receives the retry only after the application backoff elapses.
"""

import asyncio
from time import monotonic
from typing import cast

import pytest
from tests.fixtures.queue_job import QueueJob

from titancore import Application
from titancore.concurrency import ConcurrencyServiceProvider
from titancore.config import Repository
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.queue import Job, QueueManager, QueueServiceProvider
from titancore.queue.exceptions import JobFailedError

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_retry_waits_for_configured_backoff(
    redis_url: str, queue_name: str
) -> None:
    """Retry once with the same receipt after the minimum delay.

    Args:
        redis_url: Real disposable Redis service.
        queue_name: Owned test namespace.
    """
    attempt_times: list[float] = []

    class RetryJob(Job):
        """Fail once so Taskiq must publish the second attempt.

        The test observes start times inside the real worker.
        """

        async def handle(self, payload: dict[str, object]) -> object:
            """Return the submitted data on the second invocation.

            Args:
                payload: Values supplied through the queue.
            """
            attempt_times.append(monotonic())
            if len(attempt_times) == 1:
                message = "test transient error"
                raise ValueError(message)
            return payload

    delay = 0.5
    attempts = 2
    application = Application()
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("queue.url", redis_url)
    config.set("queue.name", queue_name)
    config.set("queue.retries", attempts)
    config.set("queue.backoff", delay)
    config.set("queue.jobs", [RetryJob])
    application.bind(RetryJob)
    application.register(
        ConcurrencyServiceProvider(),
        QueueServiceProvider(),
    )
    async with application:
        manager = await application.get(QueueManager)
        receipt = await manager.dispatch(RetryJob, {"id": 1})
        stop = asyncio.Event()
        worker = asyncio.create_task(manager.work(stop))
        try:
            assert await receipt.wait(seconds=10) == {"id": 1}
            assert len(attempt_times) == attempts
            assert attempt_times[1] - attempt_times[0] >= delay
        finally:
            stop.set()
            await asyncio.wait_for(worker, 10)


async def test_timed_out_job_frees_its_worker_slot(
    redis_url: str, queue_name: str
) -> None:
    """Record a safe failure and let another delivery use that slot.

    Args:
        redis_url: Real disposable Redis service.
        queue_name: Owned test namespace.
    """
    application = Application()
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("queue.url", redis_url)
    config.set("queue.name", queue_name)
    config.set("queue.retries", 1)
    config.set("queue.concurrency", 1)
    config.set("queue.timeout", 1)
    config.set("queue.jobs", [QueueJob])
    application.bind(QueueJob)
    application.register(
        ConcurrencyServiceProvider(),
        QueueServiceProvider(),
    )
    async with application:
        manager = await application.get(QueueManager)
        timed_out = await manager.dispatch(QueueJob, {"hang": True})
        following = await manager.dispatch(QueueJob, {"id": 1})
        stop = asyncio.Event()
        worker = asyncio.create_task(manager.work(stop))
        try:
            with pytest.raises(JobFailedError):
                await timed_out.wait(seconds=10)
            assert await following.wait(seconds=10) == {"id": 1}
        finally:
            stop.set()
            await asyncio.wait_for(worker, 10)
