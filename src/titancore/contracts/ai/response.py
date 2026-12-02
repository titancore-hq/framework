"""Describe a provider-independent AI response.

Application output types remain visible without native message objects.
"""

from collections.abc import Mapping
from typing import Protocol


class Response[OutputT](Protocol):
    """Expose assistant text, typed output, and token counts.

    Each response belongs to one completed agent invocation.
    """

    @property
    def text(self) -> str:
        """Read the assistant's textual response.

        Returns:
            Assistant text from the final model message.
        """
        ...

    @property
    def output(self) -> OutputT:
        """Read the validated application output.

        Returns:
            Text or an application Pydantic model.
        """
        ...

    @property
    def usage(self) -> Mapping[str, int]:
        """Read normalized provider token counts.

        Returns:
            Token counts when supplied by the provider.
        """
        ...


__all__ = ["Response"]
