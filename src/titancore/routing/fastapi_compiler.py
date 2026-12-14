"""Compile route declarations into a FastAPI application.

The compiler is the only routing module that imports FastAPI directly.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute

from titancore.routing.action import resolve_action
from titancore.routing.exceptions import (
    INCOMPLETE_ROUTE_ERROR,
    INVALID_COMPILED_ROUTE_ERROR,
    RouteCompilationError,
    RouteRegistrationError,
)
from titancore.routing.middleware_route import middleware_route

if TYPE_CHECKING:
    from collections.abc import Callable

    from dishka import AsyncContainer

    from titancore.routing.router import Router


def install_routes(
    application: FastAPI,
    router: Router,
    *,
    resolver: Callable[[AsyncContainer | None, object], object] | None = None,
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
            route_class_override=middleware_route(definition.middleware_stack),
        )

        if definition.middleware_stack:
            route = compiled.routes[-1]
            if not isinstance(route, APIRoute):
                raise RouteCompilationError(INVALID_COMPILED_ROUTE_ERROR)

    router.validate()
    application.include_router(compiled)
    router.freeze()


__all__ = ["install_routes"]
