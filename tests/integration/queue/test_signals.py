"""Verify native process signal shutdown of queue workers.

Each subprocess constructs its own application and resource pools.
"""

import asyncio
import signal
import sys
from typing import cast

import pytest
from tests.fixtures.queue_job import QueueJob

from titancore import Application
from titancore.concurrency import ConcurrencyServiceProvider
from titancore.config import Repository
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.queue import QueueManager, QueueServiceProvider

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM])
async def test_worker_signal(
    redis_url: str, number: signal.Signals, queue_name: str
) -> None:
    """Drain an in-flight job before returning the native signal status.

    Args:
        redis_url: Existing isolated Redis service.
        number: Signal sent only to the owned child process.
        queue_name: Owned test namespace.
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
    async with application:
        manager = await application.get(QueueManager)
        receipt = await manager.dispatch(QueueJob, {"observe_start": True})
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "tests.fixtures.queue_worker",
            redis_url,
            queue_name,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            assert process.stdout is not None
            line = await asyncio.wait_for(process.stdout.readline(), 15)
            if line == b"READY\n":
                line = await asyncio.wait_for(process.stdout.readline(), 15)
            assert line == b"STARTED\n"
            process.send_signal(number)
            _stdout, stderr = await asyncio.wait_for(process.communicate(), 15)
            assert process.returncode == 128 + number, stderr
            assert await receipt.wait(5) == {"observe_start": True}
        finally:
            if process.returncode is None:
                process.kill()
                await asyncio.wait_for(process.communicate(), 10)
