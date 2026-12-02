"""Expose public dialogue projections over the shared checkpoint store.

Application models retain session ownership and metadata.
"""

from titancore.ai.memory.conversation import Conversation
from titancore.ai.memory.message import Message

__all__ = ["Conversation", "Message"]
