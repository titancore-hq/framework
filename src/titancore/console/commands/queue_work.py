"""Run a durable queue worker with native process signal handling.

The separate Console kernel owns application startup and shutdown.
"""

import asyncio
import signal
from typing import ClassVar

from titancore.console.command import Command
from titancore.queue.manager import QueueManager


class QueueWorkCommand(Command):
    """Run the existing queue receiver until the process is asked to stop.

    Worker applications construct their own resource pools.
    """

    signature: ClassVar[str] = "queue:work"
    description: ClassVar[str] = "Process durable Redis jobs."

    def __init__(self, queue: QueueManager) -> None:
        """Retain the application-owned queue service.

        Args:
            queue: Configured durable queue adapter.
        """
        self._queue = queue

    async def handle(self) -> int:
        """Drain active work on native interrupt or termination signals.

        Returns:
            Zero for normal stop, or the native signal exit convention.
        """
        loop = asyncio.get_running_loop()
        stop = asyncio.Event()
        status = 0

        def request_stop(number: int) -> None:
            """Request graceful shutdown through the native receiver.

            Args:
                number: Native process signal number.
            """
            nonlocal status
            status = 128 + number
            stop.set()

        previous = {
            number: signal.getsignal(number)
            for number in (signal.SIGINT, signal.SIGTERM)
        }
        try:
            for number in previous:
                loop.add_signal_handler(number, request_stop, number)
            await self._queue.work(stop)
        finally:
            for number, handler in previous.items():
                loop.remove_signal_handler(number)
                signal.signal(number, handler)
        return status


__all__ = ["QueueWorkCommand"]
