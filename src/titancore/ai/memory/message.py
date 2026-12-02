"""Expose a public conversation message without provider metadata.

Tool internals and model reasoning remain in the checkpoint engine.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Message:
    """Carry public dialogue text for an application conversation.

    Attributes:
        role: User or assistant speaker.
        content: Plain dialogue text.
    """

    role: Literal["user", "assistant"]
    content: str


__all__ = ["Message"]
