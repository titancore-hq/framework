"""Define the explicit continuation stage pipeline value.

The immutable wrapper retains author-supplied stage behavior.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from titancore.pipeline.exceptions import EMPTY_MIDDLEWARE_ERROR

if TYPE_CHECKING:
    from titancore.contracts.pipeline import (
        AsyncPipelineMiddlewareHandler,
        PipelineMiddlewareHandler,
    )


@dataclass(frozen=True, slots=True)
class ContinuationStage[InputT, OutputT]:
    """Wrap sync and async continuation handlers for explicit middleware.

    Attributes:
        sync_handler: Optional sync handler receiving its continuation.
        async_handler: Optional async handler receiving its continuation.
    """

    sync_handler: PipelineMiddlewareHandler[InputT, OutputT] | None = None
    async_handler: AsyncPipelineMiddlewareHandler[InputT, OutputT] | None = None

    def __post_init__(self) -> None:
        """Require at least one supported execution handler.

        Raises:
            ValueError: If both handler variants are missing.
        """
        if self.sync_handler is None and self.async_handler is None:
            raise ValueError(EMPTY_MIDDLEWARE_ERROR)


__all__ = ["ContinuationStage"]
