"""Adapt Taskiq retry delays to Redis Streams delivery.

Redis Streams do not interpret Taskiq's delay label.
"""

import asyncio
from typing import TYPE_CHECKING

from taskiq import SmartRetryMiddleware

if TYPE_CHECKING:
    from taskiq.kicker import AsyncKicker
    from taskiq.message import TaskiqMessage


class RetryMiddleware(SmartRetryMiddleware):
    """Wait in the existing worker slot before publishing a Taskiq retry.

    The original delivery remains unacknowledged during backoff.
    """

    async def on_send(
        self,
        kicker: "AsyncKicker[..., object]",
        message: "TaskiqMessage",
        delay: float,
    ) -> None:
        """Publish through Taskiq after waiting the computed interval.

        Args:
            kicker: Native retry publisher retaining the original job ID.
            message: Pending native delivery envelope.
            delay: Seconds computed by Taskiq's retry policy.
        """
        await asyncio.sleep(delay)
        await super().on_send(kicker, message, delay)


__all__: list[str] = []
