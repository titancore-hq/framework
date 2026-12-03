"""Proxy queue operations to the current application.

The facade owns no execution state or dependency registry.
"""

from titancore.contracts.queue import QueueManager, Result
from titancore.facades.app import App
from titancore.queue import Job


class Queue:
    """Resolve the service owned by the current application.

    Resource lifetime remains with its service provider.
    """

    @classmethod
    async def manager(cls) -> QueueManager:
        """Resolve the current application service.

        Returns:
            Application-owned service contract.
        """
        return await App.get(QueueManager)

    @classmethod
    async def dispatch(
        cls, job: type[Job], payload: dict[str, object]
    ) -> Result:
        """Forward the supplied operation to the application service.

        The concrete adapter retains validation and execution semantics.
        """
        return await (await cls.manager()).dispatch(job, payload)

    @classmethod
    async def result(cls, job_id: str) -> Result:
        """Reopen a result receipt through the current application.

        Args:
            job_id: Opaque identifier from the same queue namespace.
        """
        return (await cls.manager()).result(job_id)


__all__ = ["Queue"]
