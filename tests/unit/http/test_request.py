"""Verify request metadata and structured input through Starlette.

Nested input access reuses the framework's array support.
"""

import pytest
from tests.fixtures.auth_user import AuthUser
from tests.fixtures.http_request import http_request

from titancore.http.context import current_request
from titancore.http.exceptions import RequestParsingError

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


async def test_metadata_and_json_input() -> None:
    """Read metadata and combine JSON with query input.

    Body fields override colliding query fields.
    """
    request = http_request(
        b'{"name":"body","user":{"id":1},"nullable":null}',
        "application/json",
        {"Authorization": "bEaReR token", "X-Example": "yes"},
    )
    assert request.method() == "POST"
    assert request.is_method("post")
    assert not request.is_method("get")
    assert request.path() == "api/items"
    assert request.url() == "https://example.test/api/items"
    assert request.full_url().endswith("?page=1&name=query")
    assert request.header("x-example") == "yes"
    assert request.header("missing", "fallback") == "fallback"
    assert request.bearer_token() == "token"
    assert request.ip() == "127.0.0.1"
    assert request.query("page") == "1"
    assert request.query() == {"page": "1", "name": "query"}
    assert request.query("absent", "fallback") == "fallback"
    assert await request.json("user.id") == 1
    assert isinstance(await request.json(), dict)
    assert await request.input("name") == "body"
    assert await request.input("user.id") == 1
    assert await request.input("absent", "fallback") == "fallback"
    assert isinstance(await request.input(), dict)
    assert await request.has("nullable")
    assert not await request.has("absent")
    assert await request.only(["name"]) == {"name": "body"}
    assert "name" not in await request.except_(["name"])
    assert (await request.body()).startswith(b'{"name"')
    assert request.user() is None
    await request.close()


@pytest.mark.parametrize(
    "authorization",
    ["", "Basic token", "Bearer", "Bearer bad token", "Bearer bad\ttoken"],
)
def test_invalid_bearer_headers(authorization: str) -> None:
    """Reject missing and malformed bearer credentials.

    Parsing does not authenticate the credential.
    """
    request = http_request(headers={"Authorization": authorization})
    assert request.bearer_token() is None


async def test_form_and_raw_input() -> None:
    """Delegate form decoding and preserve raw body bytes.

    Unsupported body media types still permit query access.
    """
    form = http_request(
        b"name=body&value=two", "application/x-www-form-urlencoded"
    )
    assert await form.body() == b"name=body&value=two"
    assert await form.input("name") == "body"
    assert await form.file("name") is None
    await form.close()
    raw = http_request(b"binary", "application/octet-stream")
    assert await raw.body() == b"binary"
    assert await raw.all() == {"page": "1", "name": "query"}
    assert await raw.file("missing") is None
    await raw.close()


@pytest.mark.parametrize("body", [b"{", b"\xff", b"[]"])
async def test_invalid_object_input(body: bytes) -> None:
    """Reject malformed JSON or a non-object combined input body.

    Parsing failures expose no request contents in their diagnostic.
    """
    request = http_request(body, "application/json")
    with pytest.raises(RequestParsingError, match="Malformed request input"):
        await request.all()


def test_account_and_missing_peer() -> None:
    """Read the authentication-selected account from request state.

    Requests without a peer do not invent an IP address.
    """
    user = AuthUser("1", "", "")
    request = http_request(overrides={"state": {"user": user}, "client": None})
    assert request.user() is user
    assert request.ip() is None
    assert http_request(overrides={"path": "/"}).path() == "/"
    with pytest.raises(RuntimeError, match="No active framework HTTP request"):
        current_request()
