"""Verify malformed URL paths are rejected by the application stack.

The tests send server-shaped ASGI scopes through the real Foundation app.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

from titanspan.foundation import Application, ApplicationBuilder

if TYPE_CHECKING:
    from starlette.types import ASGIApp, Message, Scope

pytestmark = pytest.mark.integration
_INVALID_UTF8_PATH = b"/health/%FF"
_VALID_UTF8_PATH = b"/health/%E2%9C%93"
_MISSING_RESPONSE_START_ERROR = (
    "The ASGI application emitted no response start."
)


@pytest.mark.anyio
async def test_invalid_utf8_raw_path_is_rejected_before_dispatch() -> None:
    """Reject malformed path bytes before a matching route can execute.

    The ASGI path is already decoded, while raw_path retains the invalid
    encoded bytes supplied by the server.
    """
    application = ApplicationBuilder(Application).build()
    dispatched: list[str] = []

    async def endpoint(path: str) -> dict[str, str]:
        """Record dispatch if invalid path bytes reach a route.

        Args:
            path: Captured path parameter from the request.

        Returns:
            A safe endpoint receipt for the request.
        """
        dispatched.append(path)
        return {"path": path}

    application.router.get("/health/{path}", endpoint)
    await application.startup()
    try:
        status = await _send_request(
            application.asgi,
            path="/health/\ufffd",
            raw_path=_INVALID_UTF8_PATH,
        )
    finally:
        await application.shutdown()

    assert status == HTTPStatus.BAD_REQUEST
    assert dispatched == []


@pytest.mark.anyio
async def test_percent_encoded_valid_utf8_path_reaches_route() -> None:
    """Accept valid percent-encoded UTF-8 through the same ASGI stack.

    A malformed-path guard must not reject ordinary encoded Unicode paths.
    """
    application = ApplicationBuilder(Application).build()
    dispatched: list[str] = []

    async def endpoint(path: str) -> dict[str, str]:
        """Record the decoded route value for a valid request.

        Args:
            path: Captured path parameter from the request.

        Returns:
            The decoded path value.
        """
        dispatched.append(path)
        return {"path": path}

    application.router.get("/health/{path}", endpoint)
    await application.startup()
    try:
        status = await _send_request(
            application.asgi,
            path="/health/✓",
            raw_path=_VALID_UTF8_PATH,
        )
    finally:
        await application.shutdown()

    assert status == HTTPStatus.OK
    assert dispatched == ["✓"]


async def _send_request(
    application: ASGIApp,
    *,
    path: str,
    raw_path: bytes,
) -> int:
    """Send a deterministic HTTP request through a real ASGI application.

    Args:
        application: ASGI application created by Foundation.
        path: Unicode path exposed to routing.
        raw_path: Encoded request path retained by the ASGI server.

    Returns:
        The emitted HTTP status code.

    Raises:
        AssertionError: If the application emits no valid response start.
    """
    messages: list[Message] = []

    async def receive() -> Message:
        """Return the empty request body for this path-only request.

        The application has no body bytes to parse or consume.
        """
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        """Capture ASGI response messages for status verification.

        Args:
            message: Response event emitted by the application.
        """
        messages.append(message)

    scope: Scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": raw_path,
        "query_string": b"",
        "root_path": "",
        "headers": [(b"host", b"testserver")],
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
        "extensions": {},
        "state": {},
    }
    await application(scope, receive, send)
    for message in messages:
        if message["type"] == "http.response.start":
            status = message.get("status")
            if isinstance(status, int):
                return status
    raise AssertionError(_MISSING_RESPONSE_START_ERROR)
