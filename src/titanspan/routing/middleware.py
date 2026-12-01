"""Adapt route middleware to Starlette's response middleware boundary.

Route declarations stay framework-shaped until this adapter wraps them.
"""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, cast

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from titanspan.routing.exceptions import (
    INVALID_MIDDLEWARE_ERROR,
    INVALID_RESPONSE_ERROR,
    RouteCompilationError,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from starlette.middleware.base import RequestResponseEndpoint
    from starlette.requests import Request
    from starlette.types import ASGIApp

    from titanspan.routing.route import RouteMiddleware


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
            result = current(request, call_next)

            if inspect.isawaitable(result):
                result = await cast("Awaitable[object]", result)

            if not isinstance(result, Response):
                raise RouteCompilationError(INVALID_RESPONSE_ERROR)

            return result

        wrapped = BaseHTTPMiddleware(wrapped, dispatch=dispatch)

    return wrapped


__all__ = ["wrap_middleware"]
