"""Project and clear conversation history through existing checkpoints.

Session ownership and durable business records remain application concerns.
"""

from typing import TYPE_CHECKING, cast

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from titancore.ai.checkpoints.configuration import thread_config
from titancore.ai.memory.message import Message
from titancore.contracts.ai.conversation import (
    Conversation as ConversationContract,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from titancore.ai.checkpoints.redis import RedisCheckpointer


class Conversation(ConversationContract):
    """Read public dialogue without creating a second memory store.

    The same thread identity is used by the agent's persistent model context.
    """

    def __init__(
        self, name: str, thread_id: str, checkpoints: "RedisCheckpointer"
    ) -> None:
        """Select the checkpoint identity for one application conversation.

        Args:
            name: Stable agent identity.
            thread_id: Application-owned conversation identifier.
            checkpoints: Existing application checkpoint adapter.
        """
        self._config = thread_config("agent", name, thread_id)
        self._checkpoints = checkpoints

    async def messages(self) -> list[Message]:
        """Read public user and assistant text from the saved dialogue.

        Returns:
            Dialogue messages without tool payloads or provider metadata.
        """
        saver = await self._checkpoints.get()
        saved = await saver.aget_tuple(self._config)
        if saved is None:
            return []
        values = cast(
            "Mapping[str, object]", saved.checkpoint["channel_values"]
        )
        messages = cast("Sequence[BaseMessage]", values.get("messages", ()))
        result: list[Message] = []
        for message in messages:
            if not message.text:
                continue
            if isinstance(message, HumanMessage):
                result.append(Message("user", str(message.text)))
            elif isinstance(message, AIMessage):
                result.append(Message("assistant", str(message.text)))
        return result

    async def forget(self) -> None:
        """Delete this conversation's native checkpoint history.

        Application session metadata and business records remain untouched.
        """
        saver = await self._checkpoints.get()
        identity = cast(
            "str", self._config.get("configurable", {})["thread_id"]
        )
        await saver.adelete_thread(identity)


__all__ = ["Conversation"]
