"""Define shared application state for workflow integrations.

The graph engine owns updates to these application fields.
"""

from typing import TypedDict


class ReportState(TypedDict, total=False):
    """Describe the application-owned workflow fields.

    Nodes return patches using the same declared state shape.
    """

    value: int
    result: int


__all__ = ["ReportState"]
