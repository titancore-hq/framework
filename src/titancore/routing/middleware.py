"""Adapt route middleware to Starlette's response middleware boundary.

Route declarations stay framework-shaped until this adapter wraps them.
"""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, cast

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from titancore.routing.exceptions import (
    INVALID_MIDDLEWARE_ERROR,
    INVALID_RESPONSE_ERROR,
    RouteCompilationError,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine

    from starlette.middleware.base import RequestResponseEndpoint
    from starlette.requests import Request
    from starlette.types import ASGIApp

    from titancore.contracts.routing.types import RouteMiddleware


def wrap_middleware(
    application: ASGIApp,
    middleware: tuple[RouteMiddleware, ...],
) -> ASGIApp:
    """Wrap one compiled route in its declared middleware chain.

    Args:
        application: Compiled FastAPI route application.
        middleware: Middleware in outer-to-inner order.

    Returns:
        The route application wrapped with Starlette middleware.

    Raises:
        TypeError: If a middleware declaration is not callable.
    """
    wrapped = application

    for handler in reversed(middleware):
        if not callable(handler):
            raise RouteCompilationError(INVALID_MIDDLEWARE_ERROR)

        async def dispatch(
            request: Request,
            call_next: RequestResponseEndpoint,
            *,
            current: RouteMiddleware = handler,
        ) -> Response:
            """Invoke one route middleware handler.

            Middleware must return a Starlette response.
            """
            return await _invoke(current, request, call_next)

        wrapped = BaseHTTPMiddleware(wrapped, dispatch=dispatch)

    return wrapped


def wrap_handler(
    endpoint: Callable[[Request], Coroutine[object, object, Response]],
    middleware: tuple[RouteMiddleware, ...],
) -> Callable[[Request], Coroutine[object, object, Response]]:
    """Compose middleware around a framework request handler.

    FastAPI retains ownership of request parsing and response serialization.
    """
    for handler in reversed(middleware):
        if not callable(handler):
            raise RouteCompilationError(INVALID_MIDDLEWARE_ERROR)

        endpoint = _bind(handler, endpoint)
    return endpoint


def _bind(
    handler: RouteMiddleware,
    endpoint: RequestResponseEndpoint,
) -> Callable[[Request], Coroutine[object, object, Response]]:
    """Bind one middleware to the next request handler.

    Each closure owns one link in the middleware chain.
    """

    async def dispatch(request: Request) -> Response:
        """Run one middleware with the remaining chain.

        The endpoint still returns a native response.
        """
        return await _invoke(handler, request, endpoint)

    return dispatch


async def _invoke(
    handler: RouteMiddleware,
    request: Request,
    call_next: RequestResponseEndpoint,
) -> Response:
    """Normalize middleware call results and enforce the response boundary.

    Both synchronous and asynchronous middleware use this check.
    """
    result = handler(request, call_next)
    if inspect.isawaitable(result):
        result = await cast("Awaitable[object]", result)
    if not isinstance(result, Response):
        raise RouteCompilationError(INVALID_RESPONSE_ERROR)
    return result


__all__ = ["wrap_handler", "wrap_middleware"]
