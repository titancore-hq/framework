"""Verify framework SSE responses through native HTTP transport.

The response consumes events lazily and closes owned generators.
"""

import asyncio
from collections.abc import AsyncGenerator
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import ClientDisconnect
from starlette.types import Message, Scope

from titancore.http import EventStreamResponse, ServerSentEvent

pytestmark = pytest.mark.integration


def test_event_response() -> None:
    """Stream typed events through an actual ASGI response.

    Native HTTP transport retains the framework headers and body.
    """
    closed: list[bool] = []

    async def events() -> AsyncGenerator[ServerSentEvent, None]:
        """Yield application events with deterministic cleanup.

        Yields:
            One structured activity event.
        """
        try:
            yield ServerSentEvent(data={"ok": True}, event="completed")
        finally:
            closed.append(True)

    app = FastAPI()

    @app.get("/events")
    async def endpoint() -> EventStreamResponse:
        """Return the framework response from a native route.

        Returns:
            The delegated SSE response.
        """
        return EventStreamResponse(events(), headers={"X-Request-ID": "1"})

    with TestClient(app) as client:
        response = client.get("/events")
    assert response.text == 'event: completed\ndata: {"ok":true}\n\n'
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"
    assert response.headers["x-request-id"] == "1"
    assert closed == [True]


@pytest.mark.anyio
async def test_close_partial_stream() -> None:
    """Close the source when consumption stops early.

    The wrapper adds no queue or producer task.
    """
    closed: list[bool] = []

    async def events() -> AsyncGenerator[ServerSentEvent, None]:
        """Retain resources until the consumer closes.

        Yields:
            Two independent event records.
        """
        try:
            yield ServerSentEvent(raw_data="first")
            yield ServerSentEvent(raw_data="second")
        finally:
            closed.append(True)

    response = EventStreamResponse(events())
    # Starlette erases the concrete generator return type.
    stream = cast("AsyncGenerator[bytes, None]", response.body_iterator)
    assert await anext(stream) == b"data: first\n\n"
    await stream.aclose()
    assert closed == [True]


@pytest.mark.anyio
async def test_transport_failure_closes_source() -> None:
    """Release source resources when native sending detects a disconnect.

    The transport raises its own disconnect exception after sending fails.
    """
    closed: list[bool] = []

    async def events() -> AsyncGenerator[ServerSentEvent, None]:
        """Yield while retaining a cleanup obligation.

        Yields:
            One event whose send will fail.
        """
        try:
            yield ServerSentEvent(data="hello")
        finally:
            closed.append(True)

    async def receive() -> Message:
        """Supply native connection input.

        Returns:
            The disconnect message.
        """
        return {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        """Simulate a lost client at the native send boundary.

        Args:
            message: Outgoing response message.
        """
        if message["type"] == "http.response.body":
            raise OSError

    scope: Scope = {"type": "http", "asgi": {"spec_version": "2.4"}}
    response = EventStreamResponse(events())
    with pytest.raises(ClientDisconnect):
        await response(scope, receive, send)
    assert closed == [True]


@pytest.mark.anyio
async def test_waits_for_native_send_before_advancing_source() -> None:
    """Do not read another event while the transport applies backpressure.

    The test gates the ASGI send boundary rather than relying on timing.
    """
    first_send = asyncio.Event()
    release_send = asyncio.Event()
    produced: list[str] = []

    async def events() -> AsyncGenerator[ServerSentEvent, None]:
        """Record each event only when the response reads it.

        Yields:
            Two independent records.
        """
        for item in ("first", "second"):
            produced.append(item)
            yield ServerSentEvent(raw_data=item)

    async def receive() -> Message:
        """Supply the native receive method for the ASGI response.

        Returns:
            A disconnect message, unused on this ASGI version.
        """
        return {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        """Block the first send until the test checks the producer.

        Args:
            message: Native response message.
        """
        if message.get("body") == b"data: first\n\n":
            first_send.set()
            await release_send.wait()

    scope: Scope = {"type": "http", "asgi": {"spec_version": "2.4"}}
    response = EventStreamResponse(events())
    async with asyncio.timeout(5), asyncio.TaskGroup() as group:
        group.create_task(response(scope, receive, send))
        await first_send.wait()
        assert produced == ["first"]
        release_send.set()
    assert produced == ["first", "second"]
