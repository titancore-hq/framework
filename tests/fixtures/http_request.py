"""Construct real Starlette requests for adapter unit tests.

The fixture supplies ASGI messages without replacing the host parser.
"""

from starlette.requests import Request as BaseRequest
from starlette.types import Message, Scope

from titanspan.http import Request


def http_request(
    body: bytes = b"",
    content_type: str = "",
    headers: dict[str, str] | None = None,
    overrides: dict[str, object] | None = None,
) -> Request:
    """Create a request carrying a deterministic HTTP body.

    Args:
        body: Raw request bytes.
        content_type: Body media type.
        headers: Additional headers.
        overrides: ASGI scope overrides.

    Returns:
        Framework adapter over the real native request.
    """
    values = {"host": "example.test", "content-type": content_type}
    values.update(headers or {})
    scope: Scope = {
        "type": "http",
        "method": "POST",
        "scheme": "https",
        "path": "/api/items",
        "query_string": b"page=1&name=query",
        "headers": [
            (key.lower().encode(), value.encode())
            for key, value in values.items()
        ],
        "client": ("127.0.0.1", 1234),
        "server": ("example.test", 443),
    }
    scope.update(overrides or {})

    async def receive() -> Message:
        """Deliver one complete HTTP body message.

        Returns:
            ASGI request body.
        """
        return {"type": "http.request", "body": body, "more_body": False}

    return Request(BaseRequest(scope, receive))
