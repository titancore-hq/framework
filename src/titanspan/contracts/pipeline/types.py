"""Type pipeline continuations without introducing another container API.

Stages retain explicit synchronous and asynchronous execution modes.
"""

from collections.abc import Awaitable, Callable

type PipelineMiddlewareHandler[InputT, OutputT] = Callable[
    [InputT, Callable[[InputT], OutputT]], OutputT
]
type AsyncPipelineMiddlewareHandler[InputT, OutputT] = Callable[
    [InputT, Callable[[InputT], Awaitable[OutputT]]], Awaitable[OutputT]
]

__all__ = ["AsyncPipelineMiddlewareHandler", "PipelineMiddlewareHandler"]
