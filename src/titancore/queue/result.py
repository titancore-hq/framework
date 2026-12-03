"""Adapt native result polling to a safe application receipt.

Taskiq owns polling and timeout behavior.
"""

from taskiq.task import AsyncTaskiqTask

from titancore.contracts.queue.result import Result as ResultContract
from titancore.queue.exceptions import JobFailedError


class Result(ResultContract):
    """Expose a job identifier and bounded completion wait.

    Native task handles remain an internal implementation detail.
    """

    def __init__(self, task: AsyncTaskiqTask[object]) -> None:
        """Retain the private native result handle.

        Args:
            task: Handle created by the queue adapter.
        """
        self._task = task

    @property
    def id(self) -> str:
        """Read the opaque native delivery identifier.

        Applications must apply their own result access policy.
        """
        return self._task.task_id

    async def is_ready(self) -> bool:
        """Check the backend without waiting for the job to finish.

        An expired result is no longer ready, even if the job completed.
        """
        return await self._task.is_ready()

    async def wait(self, seconds: float = 30) -> object:
        """Wait through native polling and sanitize terminal failures.

        Args:
            seconds: Maximum completion wait in seconds.

        Returns:
            JSON-compatible application result.
        """
        if seconds <= 0:
            message = "Queue result timeout must be positive."
            raise ValueError(message)
        result = await self._task.wait_result(timeout=seconds)
        if result.is_err:
            raise JobFailedError
        return result.return_value


__all__: list[str] = []
