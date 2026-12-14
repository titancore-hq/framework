"""Test callable and controller-action route resolution.

The resolver supports direct endpoints and simple controller pairs.
"""

from __future__ import annotations

import asyncio
from inspect import signature
from typing import TYPE_CHECKING, cast

import pytest

from titancore.routing.action import resolve_action
from titancore.routing.exceptions import RouteCompilationError

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

pytestmark = pytest.mark.unit


class _Controller:
    """Provide synchronous and asynchronous route actions for tests.

    The class represents the controller type supplied to the application.
    """

    not_callable = "not an action"

    def greet(self, name: str) -> dict[str, str]:
        """Return a greeting from a synchronously resolved controller.

        The response keeps endpoint assertions deterministic.
        """
        return {"message": f"Hello, {name}!"}

    async def greet_async(self, name: str) -> dict[str, str]:
        """Return a greeting from an asynchronously resolved controller.

        The awaitable branch remains covered independently from sync actions.
        """
        return {"message": f"Hello, {name}!"}

    @staticmethod
    def greet_static(name: str) -> dict[str, str]:
        """Greet a caller without consuming a receiver argument.

        The request parameter stays visible in the compiled signature.
        """
        return {"message": f"Hello, {name}!"}


def _handler() -> dict[str, str]:
    """Return a deterministic direct endpoint payload.

    The callable is passed through without a wrapper.
    """
    return {"status": "ok"}


def _resolve_controller(_container: object, _controller: object) -> object:
    """Construct the controller used by the resolver tests.

    The parameters model the request container and its class lookup.
    """
    return _Controller()


async def _invoke(endpoint: Callable[..., object], name: str) -> object:
    """Invoke a resolved endpoint and await its wrapper result.

    The helper keeps event-loop handling out of individual assertions.
    """
    result = endpoint(name)
    return await cast("Awaitable[object]", result)


def test_resolve_action_returns_direct_callable_unchanged() -> None:
    """Keep plain endpoint callables free of an unnecessary wrapper.

    Direct functions do not need controller construction.
    """
    assert resolve_action(_handler, None) is _handler


@pytest.mark.parametrize(
    ("action", "resolver", "message"),
    [
        (object(), None, "Route actions must be callable."),
        ((_Controller,), _resolve_controller, "resolver and method name"),
        ((_Controller, 1), _resolve_controller, "method names must be text"),
        (
            (_Controller, "missing"),
            _resolve_controller,
            "callable method",
        ),
        (
            (_Controller, "not_callable"),
            _resolve_controller,
            "callable method",
        ),
    ],
)
def test_resolve_action_rejects_invalid_values(
    action: object,
    resolver: Callable[[object, object], object] | None,
    message: str,
) -> None:
    """Reject unsupported endpoint and controller-action declarations.

    Each invalid shape should fail at the route compilation boundary.
    """
    with pytest.raises(RouteCompilationError, match=message):
        resolve_action(action, resolver)


def test_resolve_action_invokes_sync_controller_method() -> None:
    """Construct a controller and preserve its FastAPI parameter shape.

    The wrapper removes the controller instance parameter from its signature.
    """
    endpoint = resolve_action(
        (_Controller, "greet"),
        _resolve_controller,
    )

    result = asyncio.run(_invoke(endpoint, "Ada"))

    assert result == {"message": "Hello, Ada!"}
    assert tuple(signature(endpoint).parameters) == ("request", "name")


def test_resolve_action_awaits_async_controller_method() -> None:
    """Await controller actions that return an awaitable result.

    Async controller methods remain compatible with FastAPI dispatch.
    """
    endpoint = resolve_action(
        (_Controller, "greet_async"),
        _resolve_controller,
    )

    result = asyncio.run(_invoke(endpoint, "Grace"))

    assert result == {"message": "Hello, Grace!"}


def test_static_controller_action_preserves_its_first_parameter() -> None:
    """Keep all declared request arguments on a static controller action.

    Static methods have no receiver to remove.
    """
    endpoint = resolve_action(
        (_Controller, "greet_static"),
        _resolve_controller,
    )
    assert tuple(signature(endpoint).parameters) == ("request", "name")
    assert asyncio.run(_invoke(endpoint, "Ada")) == {"message": "Hello, Ada!"}
