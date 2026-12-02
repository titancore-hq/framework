"""Delegate response streaming to Starlette.

The host owns iteration, disconnect handling, and transport.
"""

from collections.abc import AsyncIterable, Iterable, Mapping

from starlette.responses import StreamingResponse as BaseStreamingResponse


class StreamingResponse(BaseStreamingResponse):
    """Send a synchronous or asynchronous stream of chunks.

    Iterators own their application resource lifetime.
    """

    def __init__(
        self,
        content: AsyncIterable[str | bytes] | Iterable[str | bytes],
        status: int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
    ) -> None:
        """Configure a delegated streaming response.

        Args:
            content: Iterator yielding text or byte chunks.
            status: HTTP status code.
            headers: Additional response headers.
            media_type: Content media type.
        """
        super().__init__(
            content, status_code=status, headers=headers, media_type=media_type
        )


__all__ = ["StreamingResponse"]
