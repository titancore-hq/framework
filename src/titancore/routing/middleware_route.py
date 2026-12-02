"""Bind declared middleware to FastAPI route reconstruction.

FastAPI owns route creation; each class retains its own middleware tuple.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi.routing import APIRoute as BaseAPIRoute

from titancore.routing.middleware import wrap_handler

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine

    from starlette.requests import Request
    from starlette.responses import Response

    from titancore.contracts.routing.types import RouteMiddleware


def middleware_route(
    middleware: tuple[RouteMiddleware, ...],
) -> type[BaseAPIRoute]:
    """Bind the declared middleware to the FastAPI route handler.

    Included routers can rebuild their ASGI callables from this handler.
    """
    if not middleware:
        return BaseAPIRoute

    class MiddlewareRoute(BaseAPIRoute):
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


__all__: list[str] = []
