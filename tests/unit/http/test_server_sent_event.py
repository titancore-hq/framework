"""Verify delegated SSE validation and wire encoding.

FastAPI owns the event schema and framing rules.
"""

import pytest
from pydantic import ValidationError

from titancore.http import ServerSentEvent

pytestmark = pytest.mark.unit


def test_json_event() -> None:
    """Encode structured payloads and correlation fields.

    Unicode remains valid JSON on the wire.
    """
    event = ServerSentEvent(data={"text": "hello"}, event="chunk", id="1")
    assert event.encode() == (
        b'event: chunk\ndata: {"text":"hello"}\nid: 1\n\n'
    )


def test_raw_event() -> None:
    """Delegate multiline framing and retry metadata.

    Each native line terminator becomes a separate data field.
    """
    event = ServerSentEvent(raw_data="a\r\nb\rc", comment="ping", retry=5)
    assert event.encode() == (
        b": ping\ndata: a\ndata: b\ndata: c\nretry: 5\n\n"
    )


@pytest.mark.parametrize(
    "values",
    [
        {"event": "bad\nname"},
        {"id": "bad\0id"},
        {"retry": -1},
        {"data": "x", "raw_data": "y"},
    ],
)
def test_invalid_event(values: dict[str, object]) -> None:
    """Retain the native event validation boundary.

    Invalid metadata cannot inject additional protocol fields.
    """
    with pytest.raises(ValidationError):
        ServerSentEvent.model_validate(values)
