"""Describe durable job dispatch without exposing broker types.

Worker implementations remain in the queue adapter.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from titancore.contracts.queue.job import Job
    from titancore.contracts.queue.result import Result


class QueueManager(Protocol):
    """Dispatch registered application jobs to durable infrastructure.

    Delivery may repeat and application operations must be idempotent.
    """

    async def dispatch(
        self, job: type[Job], payload: dict[str, object]
    ) -> Result:
        """Publish JSON data for a registered job class.

        Args:
            job: Registered application job type.
            payload: Versioned application data.
        """
        ...

    def result(self, job_id: str) -> Result:
        """Reopen a result receipt in the current queue namespace.

        Args:
            job_id: Opaque identifier from a dispatch receipt.
        """
        ...


__all__ = ["QueueManager"]
