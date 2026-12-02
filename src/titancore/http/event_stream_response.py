"""Compose typed events with the existing streaming transport.

Starlette owns ASGI sends and disconnect handling; no producer is buffered.
"""

from collections.abc import AsyncGenerator, Mapping
from contextlib import aclosing

from anyio import CancelScope
from starlette.types import Receive, Scope, Send

from titancore.http.server_sent_event import ServerSentEvent
from titancore.http.streaming_response import StreamingResponse


class EventStreamResponse(StreamingResponse):
    """Stream typed events with explicit generator ownership.

    Closing or cancelling consumption closes the source generator.
    """

    def __init__(
        self,
        content: AsyncGenerator[ServerSentEvent, None],
        status: int = 200,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        """Configure the native SSE stream and response defaults.

        Args:
            content: Source generator owned by this response.
            status: HTTP status code.
            headers: Additional headers, overriding defaults when supplied.
        """
        defaults = {"cache-control": "no-cache", "x-accel-buffering": "no"}
        defaults.update(
            {key.lower(): value for key, value in (headers or {}).items()}
        )
        self._stream = self._encode(content)
        super().__init__(
            self._stream,
            status=status,
            headers=defaults,
            media_type="text/event-stream",
        )

    async def __call__(
        self, scope: Scope, receive: Receive, send: Send
    ) -> None:
        """Delegate transport and close iteration on disconnect or failure.

        Args:
            scope: Native ASGI connection metadata.
            receive: Native incoming message channel.
            send: Native outgoing message channel.
        """
        try:
            await super().__call__(scope, receive, send)
        finally:
            # Native disconnect cancellation must not interrupt cleanup.
            with CancelScope(shield=True):
                await self._stream.aclose()

    @staticmethod
    async def _encode(
        content: AsyncGenerator[ServerSentEvent, None],
    ) -> AsyncGenerator[bytes, None]:
        """Frame events lazily and close their source on exit.

        Args:
            content: Application-owned source transferred to this response.

        Yields:
            Native SSE wire records.
        """
        async with aclosing(content):
            async for event in content:
                yield event.encode()


__all__ = ["EventStreamResponse"]
