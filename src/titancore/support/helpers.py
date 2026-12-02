"""Provide small shared helpers for fluent support objects.

Fluent callbacks preserve the input value for subsequent operations.
"""

from __future__ import annotations

import numbers
from collections.abc import Callable, Sized

from titancore.support.callbacks import reject_awaitable, resolve_awaitable
from titancore.support.higher_order_tap_proxy import HigherOrderTapProxy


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
    reject_awaitable(callback(candidate), "tap callback")
    return candidate


async def tap_async[T](candidate: T, callback: Callable[[T], object]) -> T:
    """Run a callback and await its result when necessary.

    Args:
        candidate: Input value to pass to the callback.
        callback: Callable invoked by the operation.
    """
    await resolve_awaitable(callback(candidate))
    return candidate


__all__ = ["HigherOrderTapProxy", "blank", "tap", "tap_async"]
