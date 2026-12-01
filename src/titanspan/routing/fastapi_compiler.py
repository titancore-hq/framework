"""Compile route declarations into a FastAPI application.

The compiler is the only routing module that imports FastAPI directly.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute

from titanspan.routing.action import resolve_action
from titanspan.routing.exceptions import (
    INCOMPLETE_ROUTE_ERROR,
    INVALID_COMPILED_ROUTE_ERROR,
    RouteCompilationError,
    RouteRegistrationError,
)
from titanspan.routing.middleware import wrap_handler

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine

    from starlette.requests import Request
    from starlette.responses import Response

    from titanspan.contracts.routing.types import RouteMiddleware
    from titanspan.routing.router import Router


def install_routes(
    application: FastAPI,
    router: Router,
    *,
    resolver: Callable[..., object] | None = None,
) -> None:
    """Compile the router catalog into one FastAPI sub-router.

    Args:
        application: FastAPI host receiving the compiled operations.
        router: Route catalog owned by the application provider.
        resolver: Application callback used for controller actions.

    Raises:
        TypeError: If a route endpoint or middleware is invalid.
        ValueError: If a declaration has no endpoint.
    """
    if router.frozen:
        return

    compiled = APIRouter()

    for definition in router.routes:
        action = definition.action
        if action is None:
            raise RouteRegistrationError(INCOMPLETE_ROUTE_ERROR)

        endpoint = resolve_action(action, resolver)
        compiled.add_api_route(
            definition.path,
            endpoint,
            methods=list(definition.methods),
            name=definition.route_name,
            route_class_override=_route_type(definition.middleware_stack),
        )

        if definition.middleware_stack:
            route = compiled.routes[-1]
            if not isinstance(route, APIRoute):
                raise RouteCompilationError(INVALID_COMPILED_ROUTE_ERROR)

    router.validate()
    application.include_router(compiled)
    router.freeze()


def _route_type(middleware: tuple[RouteMiddleware, ...]) -> type[APIRoute]:
    """Bind the declared middleware to the FastAPI route handler.

    Included routers can rebuild their ASGI callables from this handler.
    """
    if not middleware:
        return APIRoute

    class MiddlewareRoute(APIRoute):
        """Supply the middleware chain when FastAPI builds its handler.

        The same chain applies to included and standalone routers.
        """

        def get_route_handler(
            self,
        ) -> Callable[[Request], Coroutine[object, object, Response]]:
            """Compose middleware around the delegated route handler.

            Returns:
                Native handler wrapped by the declared middleware.
            """
            return wrap_handler(super().get_route_handler(), middleware)

    return MiddlewareRoute


__all__ = ["install_routes"]
