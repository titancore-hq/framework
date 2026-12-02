"""Verify Redis job failures, deferred publication and application facades.

Native delivery owns retries; application data stays bounded JSON.
"""

import asyncio
from collections.abc import Callable
from typing import cast

import pytest
from taskiq import TaskiqResult
from taskiq.serializers import JSONSerializer
from tests.fixtures.queue_job import QueueJob

from titancore import Application
from titancore.concurrency import ConcurrencyServiceProvider
from titancore.config import Repository
from titancore.database import Database
from titancore.events import Dispatcher, EventsServiceProvider
from titancore.facades import Queue
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.queue import Job, QueueManager, QueueServiceProvider
from titancore.queue._result_backend import ResultBackend
from titancore.queue.exceptions import JobFailedError

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_queue_boundaries(
    redis_url: str, isolated_postgres_url: str, queue_name: str
) -> None:
    """Exercise terminal failure, deferred dispatch and graceful shutdown.

    Args:
        redis_url: Real disposable Redis service.
        queue_name: Owned test namespace.
        isolated_postgres_url: Owned PostgreSQL schema URL.
    """
    application = Application()
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("queue.url", redis_url)
    config.set("queue.name", queue_name)
    config.set("queue.retries", 1)
    config.set("queue.backoff", 0.01)
    application.register(
        ConcurrencyServiceProvider(),
        EventsServiceProvider(),
        QueueServiceProvider(QueueJob),
    )
    database = Database(isolated_postgres_url)
    try:
        async with application:
            manager = await application.get(QueueManager)
            events = await application.get(Dispatcher)
            receipt = await Queue.dispatch(QueueJob, {"ok": True})
            assert receipt.id
            with pytest.raises(ValueError, match="Register"):
                await manager.dispatch(Job, {})
            with pytest.raises(TypeError):
                await manager.dispatch(QueueJob, {"bad": object()})
            with pytest.raises(ValueError, match="64 KiB"):
                await manager.dispatch(QueueJob, {"large": "x" * 70_000})
            with pytest.raises(ValueError, match="positive"):
                await receipt.wait(seconds=0)
            events.listen_queued("saved", QueueJob, manager)
            async with database.session() as session:
                manager.dispatch_after_commit(session, QueueJob, {"after": 1})
                events.dispatch_after_commit(session, "saved", {"after": 2})
            failed = await Queue.dispatch(QueueJob, {"fail": True})
            stop = asyncio.Event()
            worker = asyncio.create_task(manager.work(stop))
            assert await receipt.wait(seconds=10) == {"ok": True}
            with pytest.raises(RuntimeError, match="already running"):
                await manager.work(asyncio.Event())
            with pytest.raises(JobFailedError):
                await failed.wait(seconds=10)
            await manager.close()
            await asyncio.wait_for(worker, 10)
            await manager.close()
            with pytest.raises(RuntimeError, match="closed"):
                await manager.dispatch(QueueJob, {})
    finally:
        await database.dispose()


async def test_sanitized_results(redis_url: str, queue_name: str) -> None:
    """Store native failure status without exception text or arbitrary objects.

    Args:
        redis_url: Real disposable Redis service.
        queue_name: Owned test namespace.
    """
    backend = ResultBackend(
        redis_url,
        result_ex_time=10,
        prefix_str=queue_name + ":backend",
        serializer=JSONSerializer(),
    )
    try:
        await backend.set_result(
            "invalid",
            TaskiqResult[object](
                is_err=False,
                return_value=object(),
                execution_time=0,
            ),
        )
        invalid = await backend.get_result("invalid")
        assert invalid.is_err
        assert invalid.return_value is None
        await backend.set_result(
            "failed",
            TaskiqResult[object](
                is_err=True,
                return_value="private",
                error=ValueError("private"),
                execution_time=0,
                log="private",
                labels={"private": "private"},
            ),
        )
        failed = await backend.get_result("failed")
        assert failed.is_err
        assert failed.error is None
        assert failed.return_value is None
        assert not failed.labels
        assert failed.log is None
    finally:
        await backend.shutdown()


async def test_result_storage_failure_redelivers(
    redis_url: str,
    queue_name: str,
    monkeypatch: pytest.MonkeyPatch,
    clear_claim_lock: Callable[[], None],
) -> None:
    """Retain pending delivery across explicit native claim-lock recovery.

    Args:
        redis_url: Real disposable Redis service.
        queue_name: Owned test namespace.
        monkeypatch: Inject one storage outage at the native backend boundary.
        clear_claim_lock: Explicit recovery after the owned worker stops.
    """
    fail = True
    original = ResultBackend.set_result

    async def unavailable(
        backend: ResultBackend, task_id: str, result: TaskiqResult[object]
    ) -> None:
        """Fail one save without changing native delivery or acknowledgement.

        Args:
            backend: Native Redis result adapter.
            task_id: Opaque native identifier.
            result: Native completion envelope.
        """
        nonlocal fail
        if fail:
            fail = False
            raise ConnectionError
        await original(backend, task_id, result)

    monkeypatch.setattr(ResultBackend, "set_result", unavailable)
    application = Application()
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("queue.url", redis_url)
    config.set("queue.name", queue_name)
    config.set("queue.timeout", 1)
    config.set("queue.redelivery_ms", 1000)
    application.register(
        ConcurrencyServiceProvider(), QueueServiceProvider(QueueJob)
    )
    async with application:
        manager = await application.get(QueueManager)
        receipt = await manager.dispatch(QueueJob, {"recovered": True})
        with pytest.raises(JobFailedError):
            await manager.work(asyncio.Event())
        # Upstream claim locks have no lease; recovery requires stopped workers.
        clear_claim_lock()
        # A delivery must exceed the configured native idle lease first.
        await asyncio.sleep(1.1)
        stop = asyncio.Event()
        restarted = asyncio.create_task(manager.work(stop))
        try:
            assert await receipt.wait(seconds=10) == {"recovered": True}
        finally:
            stop.set()
            await asyncio.wait_for(restarted, 10)
