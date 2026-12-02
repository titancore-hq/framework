"""Test route group prefix and name composition.

Group builders keep nested metadata local to one router.
"""

from __future__ import annotations

import pytest

from titancore.routing import Router

pytestmark = pytest.mark.unit


def _handler() -> dict[str, str]:
    """Return a deterministic grouped route payload.

    The endpoint is used only for metadata assertions.
    """
    return {"status": "ok"}


def test_group_builder_normalizes_empty_and_nested_values() -> None:
    """Compose prefixes and names while preserving nested declarations.

    Empty values should not introduce separators into the final route.
    """
    router = Router()

    router.prefix("").prefix("/").name("").name("admin").name("users").group(
        lambda: router.prefix("v1").group(
            lambda: router.get("/", _handler).name("index")
        )
    )

    route = router.routes[0]

    assert route.path == "/v1"
    assert route.route_name == "admin.users.index"
