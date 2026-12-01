"""Test route middleware adaptation at the Starlette boundary.

The adapter validates handlers and their response values.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.responses import PlainTextResponse

from titanspan.routing.exceptions import RouteCompilationError
from titanspan.routing.middleware import wrap_middleware

if TYPE_CHECKING:
    from collections.abc import Callable

    from httpx2 import Client
    from starlette.middleware.base import RequestResponseEndpoint
    from starlette.requests import Request
    from starlette.responses import Response

pytestmark = pytest.mark.unit
HTTP_OK = 200


def _application() -> FastAPI:
    """Create a small ASGI application for middleware tests.

    The application provides one endpoint for the wrapper boundary.
    """
    application = FastAPI()

    @application.get("/")
    def index() -> Response:
        """Return the baseline route response.

        The endpoint is reached only when middleware calls ``call_next``.
        """
        return PlainTextResponse("endpoint")

    return application


async def _pass_through(
    request: Request,
    call_next: RequestResponseEndpoint,
) -> Response:
    """Await the next handler without changing its response.

    This function exercises awaitable middleware results.
    """
    return await call_next(request)


def _intercept(
    _request: Request,
    _call_next: RequestResponseEndpoint,
) -> Response:
    """Return a response synchronously without calling the endpoint.

    The response proves that synchronous middleware is accepted.
    """
    return PlainTextResponse("middleware")


def _invalid_response(
    _request: Request,
    _call_next: RequestResponseEndpoint,
) -> object:
    """Return an invalid middleware value for validation tests.

    The adapter should reject this non-response result.
    """
    return "invalid"


def test_wrap_middleware_supports_sync_and_async_handlers() -> None:
    """Run middleware in declaration order around a compiled ASGI app.

    The outer async handler delegates to the inner synchronous handler.
    """
    wrapped = wrap_middleware(
        _application(),
        (_pass_through, _intercept),
    )

    with TestClient(wrapped) as client:
        response = cast("Client", client).get("/")

    assert response.status_code == HTTP_OK
    assert response.text == "middleware"


def test_wrap_middleware_rejects_non_callable_values() -> None:
    """Reject middleware entries that cannot be invoked.

    Invalid declarations should fail before an ASGI request is made.
    """
    invalid = cast("Callable[..., object]", object())

    with pytest.raises(RouteCompilationError, match="must be callable"):
        wrap_middleware(_application(), (invalid,))


def test_wrap_middleware_rejects_non_response_results() -> None:
    """Reject middleware handlers that do not return a response.

    Response validation occurs inside the request dispatch boundary.
    """
    wrapped = wrap_middleware(_application(), (_invalid_response,))

    with (
        pytest.raises(RouteCompilationError, match="must return a Response"),
        TestClient(wrapped) as client,
    ):
        cast("Client", client).get("/")
