"""Define the public contract for application route registration.

Concrete routing remains delegated to FastAPI after declaration metadata is
collected by the framework router.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable

    RouteAction = Callable[..., object]
    RouteMiddleware = Callable[..., object]


@runtime_checkable
class Router(Protocol):
    """Define route declaration and ASGI compilation operations.

    The concrete router delegates matching and response handling to FastAPI.
    """

    def get(self, path: str, action: RouteAction | None = None) -> object:
        """Register a GET route or return its decorator.

        Route metadata is retained until compilation.
        """
        ...

    def post(self, path: str, action: RouteAction | None = None) -> object:
        """Register a POST route or return its decorator.

        Route metadata is retained until compilation.
        """
        ...

    def put(self, path: str, action: RouteAction | None = None) -> object:
        """Register a PUT route or return its decorator.

        Route metadata is retained until compilation.
        """
        ...

    def patch(self, path: str, action: RouteAction | None = None) -> object:
        """Register a PATCH route or return its decorator.

        Route metadata is retained until compilation.
        """
        ...

    def delete(self, path: str, action: RouteAction | None = None) -> object:
        """Register a DELETE route or return its decorator.

        Route metadata is retained until compilation.
        """
        ...

    def any(self, path: str, action: RouteAction | None = None) -> object:
        """Register a route for every supported HTTP method.

        The supported methods match the HTTP kernel's FastAPI adapter.
        """
        ...

    def prefix(self, value: str) -> object:
        """Create a group builder with a path prefix.

        Nested builders inherit their parent group metadata.
        """
        ...

    def name(self, value: str) -> object:
        """Create a group builder with a route-name prefix.

        Names are joined with periods during registration.
        """
        ...

    def middleware(
        self,
        value: RouteMiddleware | tuple[RouteMiddleware, ...],
    ) -> object:
        """Create a group builder with inherited middleware.

        Middleware is applied outside route-local middleware.
        """
        ...

    def group(self, callback: Callable[[], object]) -> object:
        """Run a callback inside a route group.

        The callback may declare nested groups.
        """
        ...

    def freeze(self) -> None:
        """Close route registration before ASGI compilation.

        Later declarations are rejected by the concrete router.
        """
        ...


__all__ = ["Router"]
