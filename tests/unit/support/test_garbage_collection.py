"""Verify explicit collection reuses Python's collector safely.

The helper preserves automatic collector configuration and native semantics.
"""

import gc
import weakref

import pytest

from titancore.support import collect_garbage

pytestmark = pytest.mark.unit


class Cycle:
    """Retain a reference cycle that reference counting cannot release.

    The collector owns detection and finalization.
    """

    def __init__(self) -> None:
        """Create an isolated self-reference for collection tests.

        No external resources require finalization.
        """
        self.link = self


def test_collects_cycles_without_changing_policy() -> None:
    """Release unreachable cycles while preserving automatic GC settings.

    Disabling automatic collection isolates the explicit helper's effect.
    """
    enabled = gc.isenabled()
    thresholds = gc.get_threshold()
    gc.disable()
    try:
        value = Cycle()
        reference = weakref.ref(value)
        del value
        assert reference() is not None
        assert collect_garbage() > 0
        assert reference() is None
        assert not gc.isenabled()
        assert gc.get_threshold() == thresholds
    finally:
        if enabled:
            gc.enable()


def test_recursive_collection_is_skipped() -> None:
    """Avoid recursively invoking the native collector through this helper.

    Python warns that collection during collection is undefined.
    """
    results: list[int] = []

    def callback(phase: str, _information: dict[str, int]) -> None:
        """Exercise the helper during its own native collection.

        Args:
            phase: Native collector phase.
            _information: Native generation statistics.
        """
        if phase == "start":
            results.append(collect_garbage())

    gc.callbacks.append(callback)
    try:
        collect_garbage()
    finally:
        gc.callbacks.remove(callback)
    assert results == [0]


def test_invalid_generation_releases_guard() -> None:
    """Preserve native validation without blocking later collection.

    The collector remains usable after an invalid explicit request.
    """
    with pytest.raises(ValueError, match="generation"):
        collect_garbage(-1)
    assert collect_garbage(0) >= 0
