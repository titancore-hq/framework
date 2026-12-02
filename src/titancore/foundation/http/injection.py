"""Expose resolver-neutral request injection declarations.

The delegated HTTP marker and decorator remain private implementation details.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, TypeVar

from dishka import FromComponent as _FromComponent
from dishka.integrations.fastapi import inject as _inject

if TYPE_CHECKING:
    from collections.abc import Callable

T = TypeVar("T")
FromContainer = Annotated[T, _FromComponent()]


def inject[**P, ResultT](
    endpoint: Callable[P, ResultT],
) -> Callable[P, ResultT]:
    """Resolve annotated parameters through the active HTTP request scope.

    FastAPI retains the endpoint signature and request parsing.
    """
    return _inject(endpoint)


__all__ = ["FromContainer", "inject"]
