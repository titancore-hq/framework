"""Define trusted tool capabilities for model and agent integrations.

Schemas, validation, and execution remain delegated to native AI libraries.
"""

from collections.abc import Awaitable, Callable, Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class Tool(Protocol):
    """Describe a named tool exposed to a configured AI model.

    Tool definitions must originate from trusted application configuration.
    """

    @property
    def name(self) -> str:
        """Return the stable tool name exposed to the model.

        Returns:
            The native tool identifier.
        """
        ...

    @property
    def description(self) -> str:
        """Return the description provided to the model.

        Returns:
            The application-authored tool description.
        """
        ...


type ToolHandler = Callable[
    [Mapping[str, object]],
    object | Awaitable[object],
]

__all__ = ["Tool", "ToolHandler"]
