"""Describe public conversation history operations.

Checkpoint storage remains owned by the application AI integration.
"""

from collections.abc import Sequence
from typing import Protocol

from titancore.contracts.ai.message import Message


class Conversation(Protocol):
    """Read and clear a single conversation's public dialogue.

    Application business records have their own persistence lifecycle.
    """

    async def messages(self) -> Sequence[Message]:
        """Read the retained user and assistant messages.

        Returns:
            Ordered public dialogue projections.
        """
        ...

    async def forget(self) -> None:
        """Delete this conversation's checkpoint history.

        Application session metadata remains independently owned.
        """
        ...


__all__ = ["Conversation"]
