"""Expose native injection and bind the active Dishka scope.

FastAPI integration owns HTTP argument resolution and request lifetimes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dishka import Scope as DishkaScope
from dishka.integrations.fastapi import FromDishka, inject
from starlette.requests import Request
from starlette.websockets import WebSocket

from titanspan._application_context import (
    ActiveScope,
    ApplicationContextError,
    activate,
    active_application_context,
    current_scope,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from dishka import AsyncContainer
    from starlette.types import ASGIApp, Receive, Scope, Send

    from titanspan.container.container import Container

Inject = FromDishka


class RequestScopeMiddleware:
    """Open native Dishka scopes and bind them for FastAPI injection.

    The public native scope API lets the graph be built at lifespan startup.
    """

    def __init__(
        self,
        app: ASGIApp,
        root: Callable[[], AsyncContainer],
        container: Container,
    ) -> None:
        """Wrap the host and retain access to its application container.

        Args:
            app: The next ASGI application in the middleware chain.
            root: Getter for the native container after startup.
            container: Canonical framework container for the host.
        """
        self._app = app
        self._root = root
        self._container = container

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Expose a native scope for one ASGI request or connection.

        Args:
            scope: ASGI connection scope.
            receive: ASGI event receiver.
            send: ASGI event sender.
        """
        connection: Request | WebSocket
        if scope["type"] == "http":
            connection = Request(scope, receive, send)
            level = DishkaScope.REQUEST
        elif scope["type"] == "websocket":
            connection = WebSocket(scope, receive, send)
            level = DishkaScope.SESSION
        else:
            await self._app(scope, receive, send)
            return

        context = {type(connection): connection}
        async with self._root()(context=context, scope=level) as native:
            # Dishka's FastAPI decorator reads the container from ASGI state.
            connection.state.dishka_container = native
            active = ActiveScope(
                native,
                container=self._container,
                application=self._container,
                task_bound=True,
            )
            try:
                with activate(active):
                    await self._app(scope, receive, send)
            finally:
                active.invalidate()


__all__ = [
    "ActiveScope",
    "ApplicationContextError",
    "FromDishka",
    "Inject",
    "activate",
    "active_application_context",
    "current_scope",
    "inject",
]
