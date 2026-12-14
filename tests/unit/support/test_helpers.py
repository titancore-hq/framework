"""Verify fluent helper identity and synchronous callback boundaries.

The shared callback adapter preserves awaited values and cancellation.
"""

import asyncio

import pytest

from titancore.support.exceptions import AsyncCallbackUsageError
from titancore.support.helpers import HigherOrderTapProxy as ExportedProxy
from titancore.support.helpers import blank, tap, tap_async, transform, value
from titancore.support.higher_order_tap_proxy import HigherOrderTapProxy

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, True),
        ("  ", True),
        (b" ", True),
        (bytearray(b" "), True),
        ([], True),
        ({}, True),
        (False, False),
        (0, False),
        ("text", False),
        (object(), False),
    ],
)
def test_blank_values(value: object, expected: bool) -> None:
    """Keep null and empty detection distinct from booleans and numbers.

    Args:
        value: Candidate input.
        expected: Whether the helper should treat it as blank.
    """
    assert blank(value) is expected


def test_higher_order_proxy_preserves_target() -> None:
    """Invoke public methods while returning the original object.

    Missing methods and private attribute forwarding fail explicitly.
    """
    values: list[str] = []
    proxy = HigherOrderTapProxy(values)
    assert ExportedProxy is HigherOrderTapProxy
    assert proxy.call("append", "first") is values
    assert proxy.append("second") is values
    assert values == ["first", "second"]
    with pytest.raises(TypeError, match="missing"):
        proxy.call("missing")
    with pytest.raises(AttributeError, match="_private"):
        _ = proxy._private  # noqa: SLF001
    with pytest.raises(AsyncCallbackUsageError, match="sleep"):
        HigherOrderTapProxy(asyncio).sleep(0)


def test_tap_callbacks_preserve_identity() -> None:
    """Run callback side effects without replacing the fluent value.

    The proxy form preserves the original object as well.
    """
    values: list[str] = []
    assert tap(values, lambda target: target.append("observed")) is values
    proxy = tap(values)
    assert isinstance(proxy, HigherOrderTapProxy)
    assert proxy.append("proxy") is values
    assert values == ["observed", "proxy"]


async def test_async_tap_awaits_callbacks_and_rejects_sync_misuse() -> None:
    """Await explicit asynchronous side effects and preserve identity.

    Synchronous APIs reject coroutines instead of silently discarding them.
    """
    values: list[str] = []

    async def observe(target: list[str]) -> None:
        """Append after yielding control to the event loop.

        Args:
            target: Mutable value being observed.
        """
        await asyncio.sleep(0)
        target.append("async")

    with pytest.raises(AsyncCallbackUsageError, match="tap callback"):
        tap(values, observe)
    assert await tap_async(values, observe) is values
    assert (
        await tap_async(values, lambda target: target.append("sync")) is values
    )
    assert values == ["async", "sync"]


def test_value_invokes_callables_and_transform_falls_back() -> None:
    """Resolve lazy values and transform only present values.

    Callables are invoked, plain values pass through, and ``None``
    inputs resolve through the transform fallback.
    """
    assert value(lambda: "lazy") == "lazy"
    assert value("plain") == "plain"
    assert transform("text", str.upper) == "TEXT"
    assert transform(None, str.upper, "fallback") == "fallback"
    assert transform(None, str.upper, lambda: "lazy") == "lazy"
    assert transform(None, str.upper) is None
