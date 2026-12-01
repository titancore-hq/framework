"""Store one route declaration before FastAPI compilation.

The definition keeps fluent metadata separate from FastAPI internals.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from titanspan.routing.exceptions import (
    FROZEN_ROUTER_ERROR,
    ROUTE_METHODS_ERROR,
    ROUTE_NAME_ERROR,
    ROUTE_PATH_ERROR,
    RouteRegistrationError,
    RouterFrozenError,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    RouteAction = Callable[..., object]
    RouteMiddleware = Callable[..., object]


class RouteDefinition:
    """Hold one endpoint and its fluent route metadata.

    The definition remains mutable until the owning router is compiled.
    """

    def __init__(
        self,
        path: str,
        methods: tuple[str, ...],
        action: RouteAction | None,
        *,
        name_prefix: str = "",
        name: str | None = None,
        middleware: tuple[RouteMiddleware, ...] = (),
    ) -> None:
        """Create a route definition with normalized method metadata.

        Args:
            path: Absolute path template used by FastAPI.
            methods: Uppercase HTTP methods accepted by the route.
            action: Endpoint callable or ``None`` for decorator use.
            name_prefix: Name inherited from surrounding groups.
            name: Optional route name.
            middleware: Middleware inherited from surrounding groups.
        """
        self._path = _normalize_path(path)
        self._methods = tuple(
            dict.fromkeys(method.upper() for method in methods)
        )

        if not self._methods:
            raise RouteRegistrationError(ROUTE_METHODS_ERROR)

        self._action = action
        self._name_prefix = name_prefix
        self._route_name = name
        self._middleware = list(middleware)

    @property
    def path(self) -> str:
        """Return the normalized route path.

        The path is ready for FastAPI registration.
        """
        return self._path

    @property
    def methods(self) -> tuple[str, ...]:
        """Return the route's uppercase HTTP methods.

        Declaration order is preserved.
        """
        return self._methods

    @property
    def action(self) -> RouteAction | None:
        """Return the endpoint callable, if one has been supplied.

        Decorator declarations populate this value after registration.
        """
        return self._action

    @property
    def route_name(self) -> str | None:
        """Return the optional route name.

        A missing name lets FastAPI derive its operation name.
        """
        return self._route_name

    @property
    def middleware_stack(self) -> tuple[RouteMiddleware, ...]:
        """Return middleware in outer-to-inner declaration order.

        Group middleware appears before route-local middleware.
        """
        return tuple(self._middleware)

    def set_action(self, action: RouteAction) -> Self:
        """Attach a decorator endpoint and return this definition.

        Args:
            action: Callable that handles the registered route.

        Returns:
            This route definition for fluent use.
        """
        self._ensure_mutable()
        self._action = action
        return self

    def name(self, value: str) -> Self:
        """Set the route name and return this definition.

        Args:
            value: Non-empty name used by route inspection and URL helpers.

        Returns:
            This route definition for fluent use.
        """
        self._ensure_mutable()
        if not value:
            raise RouteRegistrationError(ROUTE_NAME_ERROR)

        self._route_name = _join_names(self._name_prefix, value)
        return self

    def middleware(
        self,
        value: RouteMiddleware | Sequence[RouteMiddleware],
    ) -> Self:
        """Append route middleware and return this definition.

        Args:
            value: One middleware callable or an ordered sequence.

        Returns:
            This route definition for fluent use.
        """
        self._ensure_mutable()
        values = (value,) if callable(value) else tuple(value)
        self._middleware.extend(values)
        return self

    _frozen = False

    def freeze(self) -> None:
        """Make the installed definition immutable.

        The router calls this after validating its complete catalog.
        """
        self._frozen = True

    def _ensure_mutable(self) -> None:
        """Reject changes to declarations already installed by a router.

        The catalog and the HTTP host must describe the same route.
        """
        if self._frozen:
            raise RouterFrozenError(FROZEN_ROUTER_ERROR)


def _normalize_path(path: str) -> str:
    """Normalize one route path without changing parameter expressions.

    Args:
        path: Path supplied by an application route declaration.

    Returns:
        A slash-prefixed path without a trailing slash except for ``/``.

    Raises:
        RouteRegistrationError: If a path contains a query string or
            fragment.
    """
    if not path or "?" in path or "#" in path:
        raise RouteRegistrationError(ROUTE_PATH_ERROR)

    normalized = f"/{path.lstrip('/')}"
    if len(normalized) > 1:
        normalized = normalized.rstrip("/")

    return normalized


def _join_names(prefix: str, name: str) -> str:
    """Join a group prefix and route name with one period.

    Args:
        prefix: Name prefix inherited from a route group.
        name: Route-local name.

    Returns:
        The combined route name.
    """
    if not prefix:
        return name

    return prefix.rstrip(".") + "." + name.strip(".")


__all__ = ["RouteDefinition"]
