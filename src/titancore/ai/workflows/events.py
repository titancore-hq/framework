"""Publish explicit application activity through native workflow streams.

Application schemas decide which fields are safe to expose to API clients.
"""

from collections.abc import Mapping

# Native stream context stays inside this graph integration boundary.
from langgraph.config import (  # pyright: ignore[reportMissingTypeStubs]
    get_stream_writer,
)


def emit(event: Mapping[str, object]) -> None:
    """Publish one application event from a running workflow step.

    Args:
        event: Public application metadata without hidden model reasoning.
    """
    get_stream_writer()(dict(event))


__all__ = ["emit"]
