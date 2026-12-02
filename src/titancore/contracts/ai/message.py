"""Describe public conversation text independently of model providers.

Implementations expose immutable message projections.
"""

from typing import Literal, Protocol


class Message(Protocol):
    """Describe one user or assistant message.

    Provider metadata and internal tool messages are excluded.
    """

    @property
    def role(self) -> Literal["user", "assistant"]:
        """Read the speaker role.

        Returns:
            The user or assistant role.
        """
        ...

    @property
    def content(self) -> str:
        """Read the public dialogue text.

        Returns:
            The message's text content.
        """
        ...


__all__ = ["Message"]
