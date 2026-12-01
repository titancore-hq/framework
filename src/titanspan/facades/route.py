"""Expose framework-shaped route declarations through a scoped facade.

The facade is active only while the route service provider evaluates routes.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING, overload

from titanspan.routing.context import current_router, router_context
from titanspan.routing.exceptions import (
    NO_ACTIVE_ROUTER_ERROR,
    RouteDiscoveryError,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Sequence

    from titanspan.contracts.routing.types import RouteAction, RouteMiddleware
    from titanspan.routing.group import RouteGroupBuilder
    from titanspan.routing.route import RouteDefinition
    from titanspan.routing.router import Router


class Route:
    """Provide static-looking declarations for one active router.

    The context-local state prevents route calls from leaking between apps.
    """

    @classmethod
    @contextmanager
    def using(cls, router: Router) -> Generator[None, None, None]:
        """Set one router while a route module is evaluated.

        Args:
            router: Router receiving declarations made in the context.

        Yields:
            Control to the route module.
        """
        with router_context(router):
            yield

    @classmethod
    @overload
    def get(cls, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a GET decorator for the active router.

        The decorator preserves the endpoint callable.
        """

    @classmethod
    @overload
    def get(cls, path: str, action: RouteAction) -> RouteDefinition:
        """Register one GET route on the active router.

        The route remains mutable until compilation.
        """

    @classmethod
    def get(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register a GET route or return its decorator.

        Omit the action when using decorator syntax.
        """
        router = cls._router()
        return router.get(path) if action is None else router.get(path, action)

    @classmethod
    @overload
    def post(cls, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a POST decorator for the active router.

        The decorator preserves the endpoint callable.
        """

    @classmethod
    @overload
    def post(cls, path: str, action: RouteAction) -> RouteDefinition:
        """Register one POST route on the active router.

        The route remains mutable until compilation.
        """

    @classmethod
    def post(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register a POST route or return its decorator.

        Omit the action when using decorator syntax.
        """
        router = cls._router()
        return (
            router.post(path) if action is None else router.post(path, action)
        )

    @classmethod
    @overload
    def put(cls, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a PUT decorator for the active router.

        The decorator preserves the endpoint callable.
        """

    @classmethod
    @overload
    def put(cls, path: str, action: RouteAction) -> RouteDefinition:
        """Register one PUT route on the active router.

        The route remains mutable until compilation.
        """

    @classmethod
    def put(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register a PUT route or return its decorator.

        Omit the action when using decorator syntax.
        """
        router = cls._router()
        return router.put(path) if action is None else router.put(path, action)

    @classmethod
    @overload
    def patch(cls, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a PATCH decorator for the active router.

        The decorator preserves the endpoint callable.
        """

    @classmethod
    @overload
    def patch(cls, path: str, action: RouteAction) -> RouteDefinition:
        """Register one PATCH route on the active router.

        The route remains mutable until compilation.
        """

    @classmethod
    def patch(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register a PATCH route or return its decorator.

        Omit the action when using decorator syntax.
        """
        router = cls._router()
        return (
            router.patch(path) if action is None else router.patch(path, action)
        )

    @classmethod
    @overload
    def delete(cls, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a DELETE decorator for the active router.

        The decorator preserves the endpoint callable.
        """

    @classmethod
    @overload
    def delete(cls, path: str, action: RouteAction) -> RouteDefinition:
        """Register one DELETE route on the active router.

        The route remains mutable until compilation.
        """

    @classmethod
    def delete(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register a DELETE route or return its decorator.

        Omit the action when using decorator syntax.
        """
        router = cls._router()
        return (
            router.delete(path)
            if action is None
            else router.delete(path, action)
        )

    @classmethod
    @overload
    def any(cls, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a decorator for every supported HTTP method.

        The decorator preserves the endpoint callable.
        """

    @classmethod
    @overload
    def any(cls, path: str, action: RouteAction) -> RouteDefinition:
        """Register one route for every supported HTTP method.

        The route remains mutable until compilation.
        """

    @classmethod
    def any(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register every supported HTTP method or return its decorator.

        Omit the action when using decorator syntax.
        """
        router = cls._router()
        return router.any(path) if action is None else router.any(path, action)

    @classmethod
    def prefix(cls, value: str) -> RouteGroupBuilder:
        """Create a group builder with a path prefix.

        Nested groups inherit this prefix.
        """
        return cls._router().prefix(value)

    @classmethod
    def name(cls, value: str) -> RouteGroupBuilder:
        """Create a group builder with a route-name prefix.

        Nested routes receive the combined name.
        """
        return cls._router().name(value)

    @classmethod
    def middleware(
        cls,
        value: RouteMiddleware | Sequence[RouteMiddleware],
    ) -> RouteGroupBuilder:
        """Create a group builder with inherited middleware.

        Route-local middleware is applied inside this group middleware.
        """
        return cls._router().middleware(value)

    @classmethod
    def group(cls, callback: Callable[[], object]) -> object:
        """Run a callback inside an unmodified route group.

        The callback may declare nested groups.
        """
        return cls._router().group(callback)

    @classmethod
    def _router(cls) -> Router:
        """Return the router active for the current route module.

        Raises:
            RuntimeError: If a route facade call is outside discovery.
        """
        router = current_router()
        if router is None:
            raise RouteDiscoveryError(NO_ACTIVE_ROUTER_ERROR)

        return router


__all__ = ["Route"]
