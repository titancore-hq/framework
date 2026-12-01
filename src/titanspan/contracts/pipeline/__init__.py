"""Expose pipeline callback contracts.

These aliases describe application-owned stage continuations.
"""

from titanspan.contracts.pipeline.types import (
    AsyncPipelineMiddlewareHandler,
    PipelineMiddlewareHandler,
)

__all__ = ["AsyncPipelineMiddlewareHandler", "PipelineMiddlewareHandler"]
