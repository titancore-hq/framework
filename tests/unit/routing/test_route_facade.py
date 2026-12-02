"""Test the framework-shaped route facade delegation.

The facade forwards declarations to the active application router.
"""

from __future__ import annotations

import pytest

from titancore.facades import Route
from titancore.routing import Router

pytestmark = pytest.mark.unit
ROUTE_COUNT = 10
SUPPORTED_METHOD_COUNT = 7


def _handler() -> dict[str, str]:
    """Return a deterministic facade route payload.

    The endpoint is shared by each declaration form.
    """
    return {"status": "ok"}


def _middleware(*_args: object) -> object:
    """Provide a callable facade middleware value.

    The value is retained as route metadata in this unit test.
    """
    return None


def test_route_facade_delegates_all_http_methods_and_groups() -> None:
    """Expose direct, decorator, and grouped declarations consistently.

    Every public facade method should target the active router.
    """
    router = Router()

    with Route.using(router):
        Route.post("/post", _handler)
        Route.put("/put", _handler)
        Route.patch("/patch", _handler)
        Route.delete("/delete", _handler)
        Route.any("/any", _handler)

        @Route.get("/decorated")
        def decorated() -> dict[str, str]:
            """Return a decorated facade route payload.

            The decorator retains this function identity.
            """
            return {"status": "decorated"}

        Route.prefix("/prefix").group(lambda: Route.get("/route", _handler))
        Route.name("named").group(
            lambda: Route.get("/route", _handler).name("route")
        )
        Route.middleware(_middleware).group(
            lambda: Route.get("/middleware", _handler)
        )
        Route.group(lambda: Route.get("/plain", _handler))

    assert len(router.routes) == ROUTE_COUNT
    assert router.routes[0].methods == ("POST",)
    assert router.routes[1].methods == ("PUT",)
    assert router.routes[2].methods == ("PATCH",)
    assert router.routes[3].methods == ("DELETE",)
    assert len(router.routes[4].methods) == SUPPORTED_METHOD_COUNT
    assert router.routes[5].action is decorated
    assert router.routes[6].path == "/prefix/route"
    assert router.routes[7].route_name == "named.route"
    assert router.routes[8].middleware_stack == (_middleware,)
