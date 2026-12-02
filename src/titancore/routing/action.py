"""Resolve route callables and simple controller action pairs.

The HTTP compiler delegates controller construction to the application.
"""

from __future__ import annotations

import inspect
from functools import wraps
from typing import TYPE_CHECKING, cast

from starlette.concurrency import run_in_threadpool

from titancore.routing.exceptions import (
    INVALID_ACTION_ERROR,
    INVALID_CONTROLLER_ACTION_ERROR,
    INVALID_CONTROLLER_ERROR,
    INVALID_METHOD_NAME_ERROR,
    RouteCompilationError,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

_CONTROLLER_ACTION_PARTS = 2


def resolve_action(
    action: object,
    resolver: Callable[..., object] | None,
) -> Callable[..., object]:
    """Return a FastAPI endpoint for one route declaration.

    Args:
        action: A callable or ``(Controller, method_name)`` pair.
        resolver: Application callback used to construct controllers.

    Returns:
        A callable endpoint suitable for FastAPI.

    Raises:
        TypeError: If the action shape is unsupported.
    """
    if not isinstance(action, tuple):
        if not callable(action):
            raise RouteCompilationError(INVALID_ACTION_ERROR)
        return action

    parts = cast("tuple[object, ...]", action)
    if len(parts) != _CONTROLLER_ACTION_PARTS or resolver is None:
        raise RouteCompilationError(INVALID_CONTROLLER_ERROR)

    controller, method_name = parts
    if not isinstance(method_name, str):
        raise RouteCompilationError(INVALID_METHOD_NAME_ERROR)

    target = getattr(controller, method_name, None)
    if target is None or not callable(target):
        raise RouteCompilationError(INVALID_CONTROLLER_ACTION_ERROR)

    @wraps(target)
    async def invoke(*args: object, **kwargs: object) -> object:
        """Resolve one controller and invoke its selected action.

        The wrapper preserves the selected method's FastAPI signature.
        """
        instance = await _await_result(resolver(controller))
        bound = cast("Callable[..., object]", getattr(instance, method_name))
        if inspect.iscoroutinefunction(bound):
            result: object = bound(*args, **kwargs)
        else:
            result = await run_in_threadpool(bound, *args, **kwargs)

        return await _await_result(result)

    signature = inspect.signature(target)
    parameters = tuple(signature.parameters.values())
    descriptor = inspect.getattr_static(controller, method_name)
    if isinstance(controller, type) and inspect.isfunction(descriptor):
        parameters = parameters[1:]
    invoke.__dict__["__signature__"] = signature.replace(
        parameters=parameters,
    )
    return invoke


async def _await_result(result: object) -> object:
    """Normalize synchronous and asynchronous controller operations.

    Both construction and invocation may return an awaitable.
    """
    if inspect.isawaitable(result):
        return await cast("Awaitable[object]", result)
    return result


__all__ = ["resolve_action"]
