"""Expose native injection and bind the active Dishka scope.

FastAPI integration owns HTTP argument resolution and request lifetimes.
"""

from asyncio import current_task
from collections.abc import Callable, Generator
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import uuid4

from dishka import AsyncContainer
from dishka import Scope as DishkaScope
from dishka.integrations.fastapi import FromDishka, inject
from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.websockets import WebSocket
from structlog.contextvars import bound_contextvars

Inject = FromDishka


class ActiveScope:
    """Expose resolution within one native scope's lifetime.

    Request scopes are owned by the task that entered them.
    """

    def __init__(self, native: AsyncContainer, *, task_bound: bool) -> None:
        """Record the native resolver and its optional task owner.

        Args:
            native: Dishka application or request container.
            task_bound: Restrict resolution to the task opening this scope.
        """
        self._native = native
        self._owner = current_task() if task_bound else None
        self._open = True

    @property
    def native(self) -> AsyncContainer:
        """Expose the native container while this scope is active.

        Returns:
            The active native Dishka container.
        """
        if not self._open or (
            self._owner is not None and self._owner is not current_task()
        ):
            message = "Resolution requires an active scope in this task."
            raise RuntimeError(message)
        return self._native

    async def make[T](self, dependency: type[T]) -> T:
        """Resolve a typed dependency through Dishka.

        Args:
            dependency: Registered service type.

        Returns:
            The resolved service.
        """
        return await self.native.get(dependency)

    def invalidate(self) -> None:
        """End access through this context binding.

        Dishka remains responsible for resource cleanup.
        """
        self._open = False


_active: ContextVar[ActiveScope | None] = ContextVar(
    "titanspan_active_scope",
    default=None,
)


def current_scope() -> ActiveScope:
    """Return the context-local resolver.

    Returns:
        The current application or execution scope.
    """
    scope = _active.get()
    if scope is None:
        message = "Resolution requires an active application or scope."
        raise RuntimeError(message)
    return scope


@contextmanager
def activate(scope: ActiveScope) -> Generator[None]:
    """Bind a scope for facade resolution and restore the previous binding.

    Args:
        scope: Native resolver with its lifetime already managed by the caller.
    """
    token = _active.set(scope)
    try:
        with bound_contextvars(execution_id=uuid4().hex):
            yield
    finally:
        _active.reset(token)


class RequestScopeMiddleware:
    """Open native Dishka scopes and bind them for FastAPI injection.

    The public native scope API lets the graph be built at lifespan startup.
    """

    def __init__(
        self, app: ASGIApp, root: Callable[[], AsyncContainer]
    ) -> None:
        """Wrap the host and retain access to its application container.

        Args:
            app: The next ASGI application in the middleware chain.
            root: Getter for the native container after startup.
        """
        self._app = app
        self._root = root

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
            active = ActiveScope(native, task_bound=True)
            try:
                with activate(active):
                    await self._app(scope, receive, send)
            finally:
                active.invalidate()


__all__ = ["FromDishka", "Inject", "inject"]
