"""Delegate event validation and SSE framing to FastAPI.

Applications retain their payload schemas and event categories.
"""

import json

from fastapi.encoders import jsonable_encoder
from fastapi.sse import ServerSentEvent as BaseServerSentEvent
from fastapi.sse import format_sse_event


class ServerSentEvent(BaseServerSentEvent):
    """Represent one validated event with native wire encoding.

    FastAPI validates metadata and formats multiline protocol fields.
    """

    def encode(self) -> bytes:
        """Encode the payload and delegate native event framing.

        Returns:
            UTF-8 SSE bytes ending with a blank line.
        """
        data = self.raw_data
        if data is None and self.data is not None:
            data = json.dumps(
                jsonable_encoder(self.data), separators=(",", ":")
            )
        return format_sse_event(
            data_str=data,
            event=self.event,
            id=self.id,
            retry=self.retry,
            comment=self.comment,
        )


__all__ = ["ServerSentEvent"]
