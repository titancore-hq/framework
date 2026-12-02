"""Sanitize native Redis results before their JSON serialization.

The native backend owns persistence, expiry and retrieval.
"""

from taskiq import TaskiqResult
from taskiq_redis import RedisAsyncResultBackend

from titancore.queue.serialization import validate_json


class ResultBackend(RedisAsyncResultBackend[object]):
    """Persist safe status and bounded result data without logs or labels.

    Native exceptions are never reconstructed from persisted result data.
    """

    async def set_result(
        self, task_id: str, result: TaskiqResult[object]
    ) -> None:
        """Strip exception details and native metadata before storage.

        Args:
            task_id: Native job identifier.
            result: Worker completion envelope.
        """
        value = None if result.is_err else result.return_value
        failed = result.is_err
        try:
            validate_json(value)
        except (TypeError, ValueError):
            failed = True
            value = None
        await super().set_result(
            task_id,
            TaskiqResult[object](
                is_err=failed,
                return_value=value,
                execution_time=result.execution_time,
                error=None,
                log=None,
                labels={},
            ),
        )


__all__: list[str] = []
