"""Define the trusted HTML rendering contract.

Callers can request markup through this structural contract.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class HtmlRenderable(Protocol):
    """Expose an explicitly trusted HTML representation.

    Callers can request markup through this structural contract.
    """

    def to_html(self) -> str:
        """Return trusted HTML markup.

        Returns:
            Markup representing this object.
        """
        ...


__all__ = ["HtmlRenderable"]
