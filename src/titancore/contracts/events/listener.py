"""Describe container-resolved event listener classes.

Applications retain their business decisions and event payloads.
"""

from typing import Protocol


class Listener(Protocol):
    """Handle a supplied event payload.

    Async handles may return an awaitable through the object boundary.
    """

    def handle(self, payload: object) -> object:
        """Process an application event.

        Args:
            payload: Application-owned data.
        """
        ...


__all__ = ["Listener"]
