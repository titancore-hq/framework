"""Test individual route definition normalization and metadata.

Definitions remain independent from the FastAPI compiler.
"""

from __future__ import annotations

import pytest

from titancore.routing.exceptions import RouteRegistrationError
from titancore.routing.route import RouteDefinition

pytestmark = pytest.mark.unit


def _handler() -> dict[str, str]:
    """Return a deterministic endpoint payload.

    The endpoint keeps metadata assertions independent from HTTP execution.
    """
    return {"status": "ok"}


def _middleware(*_args: object) -> object:
    """Provide a callable middleware metadata value.

    The return value is not used until compiler integration tests.
    """
    return None


def test_route_definition_normalizes_methods_path_and_metadata() -> None:
    """Normalize route data while retaining fluent metadata values.

    Fluent calls should keep returning the same route definition.
    """
    definition = RouteDefinition(
        "users/",
        ("get", "GET", "post"),
        None,
        name_prefix="admin.",
    )

    definition.set_action(_handler).name("users").middleware(_middleware)

    assert definition.path == "/users"
    assert definition.methods == ("GET", "POST")
    assert definition.action is _handler
    assert definition.route_name == "admin.users"
    assert definition.middleware_stack == (_middleware,)


def test_route_definition_accepts_middleware_sequences() -> None:
    """Append an ordered middleware sequence to a route definition.

    Sequence declarations preserve their original order.
    """
    definition = RouteDefinition("/", ("GET",), _handler)

    result = definition.middleware((_middleware, _middleware))

    assert result is definition
    assert definition.middleware_stack == (_middleware, _middleware)


def test_route_definition_rejects_invalid_values() -> None:
    """Reject empty methods, names, paths, query strings, and fragments.

    Route paths are templates, not complete URLs.
    """
    with pytest.raises(RouteRegistrationError, match="at least one"):
        RouteDefinition("/empty", (), _handler)

    with pytest.raises(RouteRegistrationError, match="non-empty"):
        RouteDefinition("", ("GET",), _handler)

    with pytest.raises(RouteRegistrationError, match="non-empty"):
        RouteDefinition("/users?active=true", ("GET",), _handler)

    definition = RouteDefinition("/users", ("GET",), _handler)
    with pytest.raises(RouteRegistrationError, match="cannot be empty"):
        definition.name("")
