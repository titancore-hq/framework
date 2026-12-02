"""Provide a JSON job for real worker process tests.

The application payload selects controlled fixture behavior.
"""

from titancore.queue import Job


class QueueJob(Job):
    """Return data or raise a synthetic application failure.

    No payload value is an actual credential.
    """

    async def handle(self, payload: dict[str, object]) -> object:
        """Exercise success and failure through native workers.

        Args:
            payload: Controlled fixture data.
        """
        if payload.get("fail"):
            message = "synthetic-private-error"
            raise ValueError(message)
        return payload
