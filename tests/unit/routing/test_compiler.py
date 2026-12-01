"""Test route catalog compilation into FastAPI.

The compiler owns the narrow adapter from route metadata to ASGI routes.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import titanspan.routing.fastapi_compiler as compiler
from titanspan.routing import Router
from titanspan.routing.exceptions import (
    RouteCompilationError,
    RouteRegistrationError,
)

if TYPE_CHECKING:
    from httpx2 import Client
    from starlette.middleware.base import RequestResponseEndpoint
    from starlette.requests import Request
    from starlette.responses import Response

pytestmark = pytest.mark.unit
HTTP_OK = 200


def _handler() -> dict[str, str]:
    """Return a deterministic compiled route payload.

    The endpoint has no external dependencies.
    """
    return {"status": "ok"}


async def _pass_through(
    request: Request,
    call_next: RequestResponseEndpoint,
) -> Response:
    """Pass a compiled request to the next route handler.

    This middleware exercises the asynchronous adapter branch.
    """
    response = await call_next(request)
    response.headers["x-route-middleware"] = "ran"
    return response


def test_install_routes_compiles_route_middleware_and_endpoint() -> None:
    """Serve a route after compiling its endpoint and middleware chain.

    FastAPI receives the final route only after the compiler finishes.
    """
    router = Router()
    router.get("/status", _handler).middleware(_pass_through)
    application = FastAPI()

    compiler.install_routes(application, router)

    with TestClient(application) as client:
        response = cast("Client", client).get("/status")

    assert response.status_code == HTTP_OK
    assert response.json() == {"status": "ok"}
    assert response.headers["x-route-middleware"] == "ran"
    with pytest.raises(RuntimeError, match="frozen"):
        router.routes[0].name("changed")


def test_install_routes_is_idempotent_after_freezing() -> None:
    """Ignore repeated compilation after the router is frozen.

    A compiled application must not receive duplicate operations.
    """
    router = Router()
    router.get("/status", _handler)
    application = FastAPI()

    compiler.install_routes(application, router)
    route_count = len(application.routes)
    compiler.install_routes(application, router)

    assert len(application.routes) == route_count


def test_install_failure_leaves_route_catalog_mutable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Preserve route mutability until the HTTP host accepts the catalog.

    An installation error must leave the declarations editable.
    """
    application = FastAPI()
    router = Router()
    route = router.get("/status", _handler)

    def reject(_router: object) -> None:
        """Simulate an HTTP host rejecting an otherwise valid catalog.

        Route compilation itself succeeds before the host raises.
        """
        message = "installation failed"
        raise RuntimeError(message)

    monkeypatch.setattr(application, "include_router", reject)
    with pytest.raises(RuntimeError, match="installation failed"):
        compiler.install_routes(application, router)
    route.name("status")
    assert not router.frozen


def test_install_routes_rejects_incomplete_fake_declaration() -> None:
    """Reject a catalog that exposes an endpoint-less declaration.

    The fake catalog isolates the compiler's defensive validation branch.
    """

    def freeze() -> None:
        """Keep the fake router mutable for compiler validation.

        The compiler must reach its own endpoint check.
        """

    fake_router = cast(
        "Router",
        SimpleNamespace(
            frozen=False,
            routes=(SimpleNamespace(action=None),),
            freeze=freeze,
        ),
    )

    with pytest.raises(RouteRegistrationError, match="endpoint"):
        compiler.install_routes(FastAPI(), fake_router)


def test_install_routes_rejects_non_api_compiled_routes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject an adapter that does not produce a FastAPI API route.

    The fake adapter models an invalid native route compiler result.
    """
    compiled = SimpleNamespace(routes=[])

    def add_invalid_route(*_args: object, **_kwargs: object) -> None:
        """Append an invalid route value to the fake compiled router.

        The compiler should reject the value before wrapping middleware.
        """
        compiled.routes.append(object())

    compiled.add_api_route = add_invalid_route

    def include_router(_router: object) -> None:
        """Accept the fake compiled router after validation.

        This branch is never reached when validation correctly fails.
        """

    def new_compiled_router() -> object:
        """Return the fake compiled router used by this test.

        The monkeypatch keeps the test independent of FastAPI internals.
        """
        return compiled

    fake_application = cast(
        "FastAPI",
        SimpleNamespace(include_router=include_router),
    )
    router = Router()
    router.get("/status", _handler).middleware(_pass_through)
    monkeypatch.setattr(compiler, "APIRouter", new_compiled_router)

    with pytest.raises(RouteCompilationError, match="invalid route"):
        compiler.install_routes(fake_application, router)
