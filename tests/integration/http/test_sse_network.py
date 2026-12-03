"""Verify streaming over actual Uvicorn TCP connections.

Clients consume independently and disconnects close native generators.
"""

import asyncio
import socket
import threading
import time
from collections.abc import AsyncGenerator, Iterator
from http import HTTPStatus

import httpx2
import pytest
import uvicorn
from fastapi import FastAPI

from titancore.http import EventStreamResponse, ServerSentEvent

pytestmark = pytest.mark.integration


async def _failing_events(
    closed: threading.Event,
) -> AsyncGenerator[ServerSentEvent, None]:
    """Yield one event and then fail while the response is open.

    Args:
        closed: Signal that the generator released its resources.

    Yields:
        The first event before the application fails.
    """
    try:
        yield ServerSentEvent(raw_data="first")
        message = "Stream source failed."
        raise RuntimeError(message)
    finally:
        closed.set()


@pytest.fixture
def streaming_server() -> Iterator[tuple[str, threading.Event]]:
    """Start an owned loopback server with deterministic resource cleanup.

    Yields:
        Local URL and a signal proving disconnect cleanup.
    """
    closed = threading.Event()
    app = FastAPI()

    @app.get("/events")
    async def endpoint(value: str = "hello") -> EventStreamResponse:
        """Stream independent application values from concurrent requests.

        Args:
            value: Test payload supplied by the client.

        Returns:
            Native transport response.
        """

        async def events() -> AsyncGenerator[ServerSentEvent, None]:
            """Yield Unicode and multiline data without a producer buffer.

            Yields:
                Two structured wire records.
            """
            yield ServerSentEvent(raw_data=value + "\n🌿", event="chunk")
            await asyncio.sleep(0)
            yield ServerSentEvent(data={"value": value}, event="completed")

        return EventStreamResponse(events())

    @app.get("/slow")
    async def slow() -> EventStreamResponse:
        """Retain a native iterator until its client disconnects.

        Returns:
            An intentionally unfinished event stream.
        """

        async def events() -> AsyncGenerator[ServerSentEvent, None]:
            """Expose closure through a thread-safe test signal.

            Yields:
                One record before waiting for disconnect cancellation.
            """
            try:
                yield ServerSentEvent(raw_data="first")
                await asyncio.Event().wait()
            finally:
                closed.set()

        return EventStreamResponse(events())

    @app.get("/error")
    async def error() -> EventStreamResponse:
        """Fail a response after Uvicorn sends its headers.

        Returns:
            A stream that raises after its first record.
        """
        return EventStreamResponse(_failing_events(closed))

    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    server = uvicorn.Server(
        uvicorn.Config(
            app, log_level="critical", lifespan="off", loop="asyncio"
        )
    )
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [listener]}, daemon=True
    )
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started:
            if time.monotonic() > deadline:
                message = "Owned streaming server did not start."
                raise RuntimeError(message)
            time.sleep(0.01)
        yield f"http://127.0.0.1:{listener.getsockname()[1]}", closed
    finally:
        server.should_exit = True
        thread.join(10)
        listener.close()
        assert not thread.is_alive()


@pytest.mark.anyio
async def test_concurrent_network_streams(
    streaming_server: tuple[str, threading.Event],
) -> None:
    """Keep independent stream data intact over concurrent TCP connections.

    Args:
        streaming_server: Owned local Uvicorn URL and cleanup signal.
    """
    url, _closed = streaming_server
    async with httpx2.AsyncClient(base_url=url, trust_env=False) as client:
        async with asyncio.TaskGroup() as group:
            tasks = [
                group.create_task(
                    client.get("/events", params={"value": str(index)})
                )
                for index in range(16)
            ]
        for index, task in enumerate(tasks):
            response = task.result()
            assert response.status_code == HTTPStatus.OK
            assert f"data: {index}\ndata: 🌿\n\n" in response.text
            assert f'"value":"{index}"' in response.text


@pytest.mark.anyio
async def test_network_disconnect_closes_generator(
    streaming_server: tuple[str, threading.Event],
) -> None:
    """Close the source when a client abandons a partial stream.

    Args:
        streaming_server: Owned local Uvicorn URL and cleanup signal.
    """
    url, closed = streaming_server
    async with (
        httpx2.AsyncClient(base_url=url, trust_env=False) as client,
        client.stream("GET", "/slow") as response,
    ):
        assert await anext(response.aiter_lines()) == "data: first"
    assert await asyncio.to_thread(closed.wait, 5)


@pytest.mark.anyio
async def test_network_failure_after_headers(
    streaming_server: tuple[str, threading.Event],
) -> None:
    """Abort the stream and release its source after sending a record.

    Args:
        streaming_server: Owned Uvicorn URL and source cleanup signal.
    """
    url, closed = streaming_server
    async with (
        httpx2.AsyncClient(base_url=url, trust_env=False) as client,
        client.stream("GET", "/error") as response,
    ):
        lines = response.aiter_lines()
        assert response.status_code == HTTPStatus.OK
        assert await anext(lines) == "data: first"
        assert await anext(lines) == ""
        with pytest.raises(httpx2.RemoteProtocolError):
            await anext(lines)
    assert closed.is_set()
