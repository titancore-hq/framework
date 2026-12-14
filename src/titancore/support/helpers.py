"""Provide small shared helpers for fluent support objects.

Fluent callbacks preserve the input value for subsequent operations.
"""

from __future__ import annotations

import gc
import numbers
from collections.abc import Callable, Sized
from threading import Lock
from typing import cast, overload

from titancore.support.callbacks import reject_awaitable, resolve_awaitable
from titancore.support.higher_order_tap_proxy import HigherOrderTapProxy

_collection_lock = Lock()


def collect_garbage(generation: int = 2) -> int:
    """Collect unreachable cycles at an explicit application boundary.

    Args:
        generation: Native generation; two requests a full collection.

    Returns:
        Native collected-object count, or zero when this helper is already
        collecting. Automatic collection and thresholds remain unchanged.

    Notes:
        Call after releasing owned resources or a measured batch boundary,
        outside collector callbacks. This does not close resources, free
        reachable objects, or guarantee a reduction in resident memory.
    """
    # Python defines recursive collection as undefined; skip overlapping calls.
    if not _collection_lock.acquire(blocking=False):
        return 0
    try:
        return gc.collect(generation)
    finally:
        _collection_lock.release()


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


@overload
def value[T](candidate: Callable[[], T]) -> T:
    """Resolve a lazy value from its zero-argument callable.

    The callable is invoked exactly once to produce the value.
    """


@overload
def value[T](candidate: T) -> T:
    """Return a plain value unchanged.

    Non-callable candidates pass through without invocation.
    """


def value(candidate: object) -> object:
    """Return a value, invoking it first when it is callable.

    Args:
        candidate: Value or zero-argument callable producing it.

    Returns:
        The resolved value.
    """
    return candidate() if callable(candidate) else candidate


def transform[T, R](
    candidate: T | None,
    callback: Callable[[T], R],
    default: R | Callable[[], R] | None = None,
) -> R | None:
    """Transform a present value or fall back when it is ``None``.

    Args:
        candidate: Value to transform.
        callback: Callable applied to present values.
        default: Fallback value or callable used for ``None`` inputs.

    Returns:
        The transformed value, or the resolved fallback.
    """
    if candidate is None:
        resolved_default = default() if callable(default) else default
        return cast("R | None", resolved_default)
    return callback(candidate)


__all__ = [
    "HigherOrderTapProxy",
    "blank",
    "collect_garbage",
    "tap",
    "tap_async",
    "transform",
    "value",
]
