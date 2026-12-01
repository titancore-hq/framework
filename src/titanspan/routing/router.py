"""Collect route declarations before the HTTP kernel compiles them.

FastAPI integration lives in a separate compiler module.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, overload

from titanspan.contracts.routing import Router as RouterContract
from titanspan.routing.exceptions import (
    DUPLICATE_ROUTE_ERROR,
    DUPLICATE_ROUTE_NAME_ERROR,
    FROZEN_ROUTER_ERROR,
    INCOMPLETE_ROUTE_ERROR,
    DuplicateRouteError,
    RouteRegistrationError,
    RouterFrozenError,
)
from titanspan.routing.group import RouteGroupBuilder
from titanspan.routing.route import RouteDefinition

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Sequence

    from titanspan.routing.route import RouteAction, RouteMiddleware

    _Group = tuple[str, str, tuple[RouteMiddleware, ...]]

_METHODS = (
    "GET",
    "POST",
    "PUT",
    "PATCH",
    "DELETE",
    "OPTIONS",
    "HEAD",
)


class Router(RouterContract):
    """Own route declarations and their nested group metadata.

    The router does not know about FastAPI or response serialization.
    """

    def __init__(self) -> None:
        """Create an empty mutable route catalog.

        Route registration remains open until the HTTP kernel attaches it.
        """
        self._routes: list[RouteDefinition] = []

        self._groups: ContextVar[tuple[_Group, ...]] = ContextVar(
            f"titanspan_route_groups_{id(self)}",
            default=(),
        )

        self._frozen = False

    @property
    def routes(self) -> tuple[RouteDefinition, ...]:
        """Return route declarations in registration order.

        The returned tuple prevents accidental catalog mutation.
        """
        return tuple(self._routes)

    @property
    def frozen(self) -> bool:
        """Return whether route registration has been compiled.

        A frozen router rejects later declarations.
        """
        return self._frozen

    @overload
    def route(
        self,
        path: str,
        action: RouteAction,
        *,
        methods: Sequence[str] = ("GET",),
    ) -> RouteDefinition:
        """Register a route with a supplied endpoint.

        The returned definition supports fluent metadata.
        """

    @overload
    def route(
        self,
        path: str,
        action: None = None,
        *,
        methods: Sequence[str] = ("GET",),
    ) -> Callable[[RouteAction], RouteAction]:
        """Return a decorator that registers a later endpoint.

        The endpoint keeps its original callable identity.
        """

    def route(
        self,
        path: str,
        action: RouteAction | None = None,
        *,
        methods: Sequence[str] = ("GET",),
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register one route or return a decorator for it.

        Args:
            path: Route path relative to active group prefixes.
            action: Optional endpoint callable.
            methods: HTTP methods accepted by the route.

        Returns:
            The route definition or a decorator retaining the endpoint.
        """
        self._ensure_mutable()

        prefix, name_prefix, middleware = self._group_values()
        definition = RouteDefinition(
            _join_path(prefix, path),
            tuple(methods),
            action,
            name_prefix=name_prefix,
            middleware=middleware,
        )

        self._ensure_unique(definition)
        self._routes.append(definition)

        if action is not None:
            return definition

        def decorate(endpoint: RouteAction) -> RouteAction:
            """Attach an endpoint to the pending route definition.

            The decorator returns the original endpoint unchanged.
            """
            definition.set_action(endpoint)
            return endpoint

        return decorate

    @overload
    def get(self, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a GET route decorator.

        The decorated endpoint is registered without wrapping it.
        """

    @overload
    def get(self, path: str, action: RouteAction) -> RouteDefinition:
        """Register a GET route directly.

        The returned definition supports fluent metadata.
        """

    def get(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register a GET route or return its decorator.

        Omit the action when using decorator syntax.
        """
        return self.route(path, action, methods=("GET",))

    @overload
    def post(self, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a POST route decorator.

        The decorated endpoint is registered without wrapping it.
        """

    @overload
    def post(self, path: str, action: RouteAction) -> RouteDefinition:
        """Register a POST route directly.

        The returned definition supports fluent metadata.
        """

    def post(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register a POST route or return its decorator.

        Omit the action when using decorator syntax.
        """
        return self.route(path, action, methods=("POST",))

    @overload
    def put(self, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a PUT route decorator.

        The decorated endpoint is registered without wrapping it.
        """

    @overload
    def put(self, path: str, action: RouteAction) -> RouteDefinition:
        """Register a PUT route directly.

        The returned definition supports fluent metadata.
        """

    def put(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register a PUT route or return its decorator.

        Omit the action when using decorator syntax.
        """
        return self.route(path, action, methods=("PUT",))

    @overload
    def patch(self, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a PATCH route decorator.

        The decorated endpoint is registered without wrapping it.
        """

    @overload
    def patch(self, path: str, action: RouteAction) -> RouteDefinition:
        """Register a PATCH route directly.

        The returned definition supports fluent metadata.
        """

    def patch(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register a PATCH route or return its decorator.

        Omit the action when using decorator syntax.
        """
        return self.route(path, action, methods=("PATCH",))

    @overload
    def delete(self, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a DELETE route decorator.

        The decorated endpoint is registered without wrapping it.
        """

    @overload
    def delete(self, path: str, action: RouteAction) -> RouteDefinition:
        """Register a DELETE route directly.

        The returned definition supports fluent metadata.
        """

    def delete(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register a DELETE route or return its decorator.

        Omit the action when using decorator syntax.
        """
        return self.route(path, action, methods=("DELETE",))

    @overload
    def any(self, path: str) -> Callable[[RouteAction], RouteAction]:
        """Return a decorator for all supported HTTP methods.

        The decorated endpoint is registered without wrapping it.
        """

    @overload
    def any(self, path: str, action: RouteAction) -> RouteDefinition:
        """Register a route for all supported HTTP methods.

        The returned definition supports fluent metadata.
        """

    def any(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> RouteDefinition | Callable[[RouteAction], RouteAction]:
        """Register a route for every supported HTTP method.

        The method set follows the HTTP kernel's supported operations.
        """
        return self.route(path, action, methods=_METHODS)

    def prefix(self, value: str) -> RouteGroupBuilder:
        """Create a group builder with a path prefix.

        Nested groups inherit the resulting prefix.
        """
        return RouteGroupBuilder(self).prefix(value)

    def name(self, value: str) -> RouteGroupBuilder:
        """Create a group builder with a route-name prefix.

        Nested routes receive the combined name.
        """
        return RouteGroupBuilder(self).name(value)

    def middleware(
        self,
        value: RouteMiddleware | Sequence[RouteMiddleware],
    ) -> RouteGroupBuilder:
        """Create a group builder with inherited middleware.

        Route-local middleware is applied inside this group middleware.
        """
        return RouteGroupBuilder(self).middleware(value)

    def group(self, callback: Callable[[], object]) -> object:
        """Run a callback inside an unmodified route group.

        Args:
            callback: Function that declares routes.

        Returns:
            The callback result.
        """
        return RouteGroupBuilder(self).group(callback)

    @contextmanager
    def group_context(
        self,
        prefix: str,
        name_prefix: str,
        middleware: tuple[RouteMiddleware, ...],
    ) -> Generator[None, None, None]:
        """Temporarily append one group's metadata to the current stack.

        Args:
            prefix: Path prefix inherited by child routes.
            name_prefix: Route-name prefix inherited by child routes.
            middleware: Middleware inherited by child routes.

        Yields:
            Control to nested route declarations.
        """
        parent = self._groups.get()
        token = self._groups.set(
            (*parent, (prefix, name_prefix, middleware)),
        )

        try:
            yield
        finally:
            self._groups.reset(token)

    def freeze(self) -> None:
        """Validate route completeness and close registration.

        An incomplete decorator declaration is rejected before compilation.
        """
        self._ensure_mutable()

        if any(route.action is None for route in self._routes):
            raise RouteRegistrationError(INCOMPLETE_ROUTE_ERROR)

        names = [
            route.route_name
            for route in self._routes
            if route.route_name is not None
        ]
        if len(names) != len(set(names)):
            raise DuplicateRouteError(DUPLICATE_ROUTE_NAME_ERROR)

        for route in self._routes:
            route.freeze()
        self._frozen = True

    def _group_values(
        self,
    ) -> tuple[str, str, tuple[RouteMiddleware, ...]]:
        """Merge active group values in declaration order.

        Context-local stacks keep nested declarations isolated.
        """
        prefix = ""
        name_prefix = ""
        middleware: list[RouteMiddleware] = []

        for child_prefix, child_name, child_middleware in self._groups.get():
            prefix = _join_path(prefix, child_prefix)
            name_prefix = _join_name(name_prefix, child_name)
            middleware.extend(child_middleware)

        return prefix, name_prefix, tuple(middleware)

    def _ensure_mutable(self) -> None:
        """Reject declarations after route compilation.

        The route catalog must remain stable for the running host.
        """
        if self._frozen:
            raise RouterFrozenError(FROZEN_ROUTER_ERROR)

    def _ensure_unique(self, candidate: RouteDefinition) -> None:
        """Reject a method and path already owned by another route.

        Different methods may share one path.
        """
        for existing in self._routes:
            if existing.path != candidate.path:
                continue

            if set(existing.methods).intersection(candidate.methods):
                raise DuplicateRouteError(DUPLICATE_ROUTE_ERROR)


def _join_path(prefix: str, path: str) -> str:
    """Join route path components without duplicate separators.

    Args:
        prefix: Group path prefix.
        path: Route-local path.

    Returns:
        The combined route path.
    """
    if not prefix:
        return path

    if path == "/":
        return prefix or "/"

    return f"{prefix.rstrip('/')}/{path.lstrip('/')}"


def _join_name(prefix: str, name: str) -> str:
    """Join route-name components while preserving framework-style dots.

    Args:
        prefix: Existing route-name prefix.
        name: Nested group name prefix.

    Returns:
        The combined route-name prefix.
    """
    if not name:
        return prefix

    if not prefix:
        return name

    return prefix.rstrip(".") + "." + name.strip(".")


__all__ = ["Router"]
