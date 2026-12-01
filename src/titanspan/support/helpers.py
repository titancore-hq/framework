"""Provide small shared helpers for fluent support objects.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations

import inspect
import numbers
from collections.abc import Awaitable, Callable, Sized
from typing import cast

from titanspan.support.exceptions import AsyncCallbackUsageError


class HigherOrderTapProxy[T]:
    """Invoke one target method while preserving the target value.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self, target: T) -> None:
        """Store the target value for subsequent method calls.

        This declaration defines a documented Titanspan boundary.
        """
        self._target = target

    def call(self, method_name: str, *args: object, **kwargs: object) -> T:
        """Call a named target method and return the original target.

        This declaration defines a documented Titanspan boundary.
        """
        method = getattr(self._target, method_name, None)
        if not callable(method):
            raise TypeError(method_name)
        result = method(*args, **kwargs)
        _reject_awaitable(result, method_name)
        return self._target

    def __getattr__(self, method_name: str) -> Callable[..., T]:
        """Create a forwarding callable for a public target method.

        This declaration defines a documented Titanspan boundary.
        """
        if method_name.startswith("_"):
            raise AttributeError(method_name)

        def forward(*args: object, **kwargs: object) -> T:
            """Invoke the selected target method.

            This declaration defines a documented Titanspan boundary.
            """
            return self.call(method_name, *args, **kwargs)

        return forward


def _reject_awaitable(result: object, source: str) -> None:
    """Reject an awaitable returned through synchronous support code.

    This declaration defines a documented Titanspan boundary.
    """
    if inspect.isawaitable(result):
        if inspect.iscoroutine(result):
            result.close()
        raise AsyncCallbackUsageError(source, "an explicit async API")


def blank(candidate: object) -> bool:
    """Return whether a value is null, whitespace, or empty.

    This declaration defines a documented Titanspan boundary.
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

    This declaration defines a documented Titanspan boundary.
    """
    if callback is None:
        return HigherOrderTapProxy(candidate)
    _reject_awaitable(callback(candidate), "tap callback")
    return candidate


async def tap_async[T](candidate: T, callback: Callable[[T], object]) -> T:
    """Run a callback and await its result when necessary.

    This declaration defines a documented Titanspan boundary.
    """
    result = callback(candidate)
    if inspect.isawaitable(result):
        await cast("Awaitable[object]", result)
    return candidate


__all__ = ["HigherOrderTapProxy", "blank", "tap", "tap_async"]
