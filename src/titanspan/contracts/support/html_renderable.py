"""Define the trusted HTML rendering contract.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class HtmlRenderable(Protocol):
    """Expose an explicitly trusted HTML representation.

    This declaration defines a documented Titanspan boundary.
    """

    def to_html(self) -> str:
        """Return trusted HTML markup.

        This declaration defines a documented Titanspan boundary.
        """
        ...


__all__ = ["HtmlRenderable"]
