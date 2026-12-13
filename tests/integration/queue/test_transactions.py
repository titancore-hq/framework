"""Verify PostgreSQL transaction boundaries with real queue delivery.

The worker observes the data that was submitted before commit.
"""

import asyncio
from typing import cast

import pytest
from redis.asyncio import Redis

from titancore import Application
from titancore.concurrency import ConcurrencyServiceProvider
from titancore.config import Repository
from titancore.database import Database
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.queue import Job, QueueManager, QueueServiceProvider

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_dispatch_after_commit_snapshots_nested_payload(
    redis_url: str, isolated_postgres_url: str, queue_name: str
) -> None:
    """Deliver the submitted values after commit and nothing after rollback.

    Args:
        redis_url: Real disposable Redis service.
        isolated_postgres_url: Owned PostgreSQL schema URL.
        queue_name: Owned test namespace.
    """
    delivered = asyncio.Queue[dict[str, object]]()

    class RecordedJob(Job):
        """Observe JSON data that reaches the real worker.

        The application owns this in-memory test observer.
        """

        async def handle(self, payload: dict[str, object]) -> None:
            """Record the arguments observed by the job.

            Args:
                payload: Values received by the real queue worker.
            """
            await delivered.put(payload)

    application = Application()
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("queue.url", redis_url)
    config.set("queue.name", queue_name)
    config.set("queue.jobs", [RecordedJob])
    application.bind(RecordedJob)
    application.register(
        ConcurrencyServiceProvider(),
        QueueServiceProvider(),
    )
    database = Database(isolated_postgres_url)
    # Redis forwards unknown keyword options at its typed client boundary.
    client = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
        redis_url
    )
    try:
        async with application, client:
            manager = await application.get(QueueManager)
            with pytest.raises(RuntimeError, match="test rollback"):
                await rollback(database, manager, RecordedJob)
            assert await client.xlen(queue_name) == 0
            nested = {"state": ["submitted"]}
            async with database.session() as session:
                manager.dispatch_after_commit(
                    session, RecordedJob, {"nested": nested}
                )
                nested["state"].append("mutated")
                assert await client.xlen(queue_name) == 0
            assert await client.xlen(queue_name) == 1
            stop = asyncio.Event()
            worker = asyncio.create_task(manager.work(stop))
            try:
                assert await asyncio.wait_for(delivered.get(), 10) == {
                    "nested": {"state": ["submitted"]}
                }
            finally:
                stop.set()
                await asyncio.wait_for(worker, 10)
    finally:
        await database.dispose()


async def rollback(
    database: Database, manager: QueueManager, job: type[Job]
) -> None:
    """Roll back a PostgreSQL transaction with a deferred queue dispatch.

    Args:
        database: Owned PostgreSQL database integration.
        manager: Application queue connected to disposable Redis.
        job: Registered test job type.
    """
    async with database.session() as session:
        manager.dispatch_after_commit(session, job, {})
        message = "test rollback"
        raise RuntimeError(message)
