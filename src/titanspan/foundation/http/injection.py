"""Expose resolver-neutral request injection declarations.

The delegated HTTP marker and decorator remain private implementation details.
"""

from typing import Annotated, TypeVar

from dishka import FromComponent as _FromComponent
from dishka.integrations.fastapi import inject

T = TypeVar("T")
FromContainer = Annotated[T, _FromComponent()]


__all__ = ["FromContainer", "inject"]
