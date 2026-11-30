"""Define durable checkpoint access for native stateful workflows.

LangGraph saver implementations own serialization and persistence behavior.
"""

from typing import Protocol, runtime_checkable


@runtime_checkable
class CheckpointStore[StateT](Protocol):
    """Describe state lookup and persistence for authorized thread IDs.

    Redis durability depends on the configured saver and operator settings.
    """

    async def get_state(self, thread_id: str) -> StateT | None:
        """Read the latest checkpoint state for one authorized thread.

        Args:
            thread_id: Authorized checkpoint thread identifier.

        Returns:
            The saved state, or ``None`` when the thread has no checkpoint.
        """
        ...

    async def put_state(self, thread_id: str, state: StateT) -> None:
        """Persist state through the configured native saver.

        Args:
            thread_id: Authorized checkpoint thread identifier.
            state: State accepted by the configured graph.
        """
        ...


__all__ = ["CheckpointStore"]
