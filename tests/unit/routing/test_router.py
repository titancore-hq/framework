"""Verify the small framework-shaped route declaration API.

These tests keep route metadata independent from FastAPI compilation.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from titancore.facades import Route
from titancore.routing import Router, RouterFrozenError
from titancore.routing.exceptions import (
    RouteDiscoveryError,
    RouteRegistrationError,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from starlette.requests import Request
    from starlette.responses import Response

pytestmark = pytest.mark.unit


async def _middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Pass one request to the next route handler.

    The callable is used only as a stable metadata value in these tests.
    """
    return await call_next(request)


def _handler() -> dict[str, str]:
    """Return a deterministic route payload for declaration tests.

    The handler keeps metadata assertions independent of HTTP execution.
    """
    return {"status": "ok"}


def test_router_registers_decorator_and_direct_routes() -> None:
    """Register direct and decorator routes with normalized metadata.

    Both declaration forms retain the original endpoint callable.
    """
    router = Router()

    direct = router.get("users", _handler).name("users.index")

    @router.post("/users")
    def create_user() -> dict[str, str]:
        """Return a deterministic creation payload.

        The function is used only as a route declaration fixture.
        """
        return {"status": "created"}

    routes = router.routes

    assert direct.path == "/users"
    assert direct.methods == ("GET",)
    assert direct.route_name == "users.index"
    assert routes[1].action is create_user
    assert routes[1].methods == ("POST",)


def test_router_groups_prefix_names_middleware_and_nesting() -> None:
    """Apply inherited group metadata to nested route declarations.

    Nested groups append prefixes and preserve middleware order.
    """
    router = Router()

    router.prefix("api").name("api").middleware(_middleware).group(
        lambda: router.prefix("v1")
        .name("v1")
        .group(lambda: router.get("/users", _handler).name("index"))
    )

    route = router.routes[0]

    assert route.path == "/api/v1/users"
    assert route.route_name == "api.v1.index"
    assert route.middleware_stack == (_middleware,)


def test_route_facade_uses_a_temporary_router_context() -> None:
    """Expose framework-shaped Route calls without global app state.

    Calls outside route discovery fail rather than leaking application state.
    """
    router = Router()

    with Route.using(router):
        Route.get("/health", _handler).name("health")

    assert router.routes[0].path == "/health"
    with pytest.raises(RouteDiscoveryError, match="active router"):
        Route.get("/outside", _handler)


def test_router_rejects_duplicates_and_changes_after_compilation() -> None:
    """Reject ambiguous declarations and mutation after ASGI compilation.

    The route catalog must remain stable after it is frozen.
    """
    router = Router()
    router.get("/health", _handler)

    with pytest.raises(ValueError, match="already registered"):
        router.get("/health", _handler)

    router.freeze()

    with pytest.raises(RouterFrozenError, match="frozen"):
        router.get("/other", _handler)


def test_router_rejects_incomplete_decorator_routes() -> None:
    """Reject a route whose decorator endpoint was never supplied.

    Compilation must not start with an unresolved endpoint declaration.
    """
    router = Router()
    router.get("/pending")

    with pytest.raises(RouteRegistrationError, match="endpoint"):
        router.freeze()


def test_router_rejects_duplicate_route_names() -> None:
    """Preserve unambiguous named routes when the catalog is finalized.

    Distinct paths still require distinct names.
    """
    router = Router()
    router.get("/first", _handler).name("shared")
    router.get("/second", _handler).name("shared")

    with pytest.raises(RouteRegistrationError, match="with this name"):
        router.freeze()
    assert not router.frozen
