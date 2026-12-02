"""Run an isolated queue worker as a real child process.

The test owns and terminates only this subprocess.
"""

import asyncio
import sys
from typing import ClassVar, cast

from tests.fixtures.queue_job import QueueJob

from titancore import Application
from titancore.concurrency import ConcurrencyServiceProvider
from titancore.config import Repository
from titancore.console.commands.queue_work import QueueWorkCommand
from titancore.foundation.console import Kernel
from titancore.queue import QueueServiceProvider


class ProbeWorkerCommand(QueueWorkCommand):
    """Announce readiness after native signal handlers are installed.

    The base command owns signal handling and worker lifecycle.
    """

    signature: ClassVar[str] = "test:worker"

    async def handle(self) -> int:
        """Schedule a readiness marker and run the actual worker.

        Returns:
            Native signal exit status.
        """
        asyncio.get_running_loop().call_later(
            0.1, lambda: (sys.stdout.write("READY\n"), sys.stdout.flush())
        )
        return await super().handle()


if __name__ == "__main__":
    application = Application()
    kernel = Kernel(application)
    config = cast("Repository", application.make(Repository))
    config.set("queue.url", sys.argv[1])
    config.set("queue.name", sys.argv[2])
    application.register(
        ConcurrencyServiceProvider(), QueueServiceProvider(QueueJob)
    )
    kernel.commands(ProbeWorkerCommand)
    raise SystemExit(kernel.handle(["test:worker"]))
