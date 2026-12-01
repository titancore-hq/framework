"""Provide small shared helpers for fluent support objects.

Fluent callbacks preserve the input value for subsequent operations.
"""

from __future__ import annotations

import inspect
import numbers
from collections.abc import Awaitable, Callable, Sized
from typing import cast

from titanspan.support.exceptions import AsyncCallbackUsageError


class HigherOrderTapProxy[T]:
    """Invoke one target method while preserving the target value.

    Fluent callbacks preserve the input value for subsequent operations.
    """

    def __init__(self, target: T) -> None:
        """Store the target value for subsequent method calls.

        Args:
            target: Object whose methods the proxy forwards.
        """
        self._target = target

    def call(self, method_name: str, *args: object, **kwargs: object) -> T:
        """Call a named target method and return the original target.

        Args:
            method_name: Name of the public method to invoke.
            *args: Positional arguments passed to the method.
            **kwargs: Keyword arguments passed to the method.
        """
        method = getattr(self._target, method_name, None)
        if not callable(method):
            raise TypeError(method_name)
        result = method(*args, **kwargs)
        _reject_awaitable(result, method_name)
        return self._target

    def __getattr__(self, method_name: str) -> Callable[..., T]:
        """Create a forwarding callable for a public target method.

        Args:
            method_name: Name of the public method to invoke.
        """
        if method_name.startswith("_"):
            raise AttributeError(method_name)

        def forward(*args: object, **kwargs: object) -> T:
            """Invoke the selected target method.

            Forward arguments and return the original proxied object.
            """
            return self.call(method_name, *args, **kwargs)

        return forward


def _reject_awaitable(result: object, source: str) -> None:
    """Reject an awaitable returned through synchronous support code.

    Args:
        result: Result returned by the callback.
        source: Name of the callback or method that returned the result.
    """
    if inspect.isawaitable(result):
        if inspect.iscoroutine(result):
            result.close()
        raise AsyncCallbackUsageError(source, "an explicit async API")


def blank(candidate: object) -> bool:
    """Return whether a value is null, whitespace, or empty.

    Whitespace-only text and empty collections count as blank.
    """
    if candidate is None:
        return True
    if isinstance(candidate, str | bytes | bytearray):
        return not candidate.strip()
    if isinstance(candidate, (bool, numbers.Number)):
        return False
    return isinstance(candidate, Sized) and len(candidate) == 0


def tap[T](
    candidate: T,
    callback: Callable[[T], object] | None = None,
) -> T | HigherOrderTapProxy[T]:
    """Run a synchronous callback or return a method proxy.

    Args:
        candidate: Input value to pass to the callback.
        callback: Callable invoked by the operation.
    """
    if callback is None:
        return HigherOrderTapProxy(candidate)
    _reject_awaitable(callback(candidate), "tap callback")
    return candidate


async def tap_async[T](candidate: T, callback: Callable[[T], object]) -> T:
    """Run a callback and await its result when necessary.

    Args:
        candidate: Input value to pass to the callback.
        callback: Callable invoked by the operation.
    """
    result = callback(candidate)
    if inspect.isawaitable(result):
        await cast("Awaitable[object]", result)
    return candidate


__all__ = ["HigherOrderTapProxy", "blank", "tap", "tap_async"]
