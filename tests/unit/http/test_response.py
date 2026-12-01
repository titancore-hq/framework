"""Verify framework responses use native serialization and headers.

The ASGI host retains response transport ownership.
"""

from datetime import UTC, datetime

import pytest

from titanspan.http import Response

pytestmark = pytest.mark.unit
HTTP_NO_CONTENT = 204
HTTP_REDIRECT = 302


def test_json_response() -> None:
    """Build JSON with host-supported values and fluent headers.

    Header updates retain the response instance.
    """
    response = Response.json(
        {"ok": True, "time": datetime(2020, 1, 1, tzinfo=UTC)}
    )
    assert response.body == b'{"ok":true,"time":"2020-01-01T00:00:00+00:00"}'
    assert response.headers["content-type"] == "application/json"
    assert response.header("X-Example", "yes") is response
    assert response.with_headers({"X-Other": "yes"}) is response
    assert response.headers["x-example"] == "yes"
    assert response.headers["x-other"] == "yes"


def test_empty_and_redirect_responses() -> None:
    """Create empty responses and host-encoded redirects.

    Plain response construction retains text serialization.
    """
    response = Response.no_content()
    assert response.status_code == HTTP_NO_CONTENT
    assert response.body == b""
    redirect = Response.redirect("/path with spaces")
    assert redirect.status_code == HTTP_REDIRECT
    assert redirect.headers["location"] == "/path%20with%20spaces"
    assert Response("hello").body == b"hello"
