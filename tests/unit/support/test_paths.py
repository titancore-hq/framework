"""Verify nested path traversal over plain mappings and sequences.

Paths helpers preserve direct-key priority, dot traversal, lazy
defaults, and intermediate container creation for repositories and
HTTP input access.
"""

import pytest

from titancore.support.paths import (
    nested_forget,
    nested_get,
    nested_has,
    nested_set,
)

pytestmark = pytest.mark.unit


def test_nested_get_reads_direct_and_dotted_values() -> None:
    """Resolve direct keys before dotted traversal of nested data.

    Literal dotted keys win over traversal, list segments index
    sequences, and callable defaults evaluate only when absent.
    """
    values: dict[str, object] = {
        "a.b": "direct",
        "user": {"roles": ["admin", "editor"], "name": None},
    }
    calls: list[bool] = []

    def fallback() -> str:
        """Record lazy default evaluation.

        Returns:
            The fallback value used for absent paths.
        """
        calls.append(True)
        return "fallback"

    assert nested_get(values, "a.b") == "direct"
    assert nested_get(values, "user.roles.1") == "editor"
    assert nested_get(values, "user.name", fallback) is None
    assert nested_get(values, "user.missing", fallback) == "fallback"
    assert nested_get(values, "user.roles.9", "absent") == "absent"
    assert nested_get(values, "user.roles.x", "absent") == "absent"
    assert calls == [True]


def test_nested_get_returns_default_for_scalar_roots() -> None:
    """Fall back when the root value cannot be traversed.

    Scalar and short-sequence roots report the supplied default.
    """
    assert nested_get(42, "anything", "fallback") == "fallback"
    assert nested_get([1, 2], "3", "fallback") == "fallback"
    assert nested_get([1, 2], "name", "fallback") == "fallback"


def test_nested_has_checks_paths_including_null_values() -> None:
    """Report existing paths even when their value is ``None``.

    Missing segments and scalar roots report ``False``.
    """
    values: dict[str, object] = {"user": {"name": None, "tags": ["a"]}}

    assert nested_has(values, "user.name")
    assert nested_has(values, "user.tags.0")
    assert not nested_has(values, "user.tags.1")
    assert not nested_has(values, "user.missing")
    assert not nested_has(42, "anything")


def test_nested_set_creates_intermediate_containers() -> None:
    """Create mappings and padded lists along a dotted path.

    Scalar intermediates are replaced with fresh mappings.
    """
    values: dict[str, object] = {"scalar": 5, "items": [1, 2]}

    nested_set(values, "nested.deep.value", "created")
    nested_set(values, "scalar.child", "replaced")
    nested_set(values, "items.0", 9)
    nested_set(values, "items.3", "padded")
    nested_set(values, "fresh.1", "created")

    assert values["nested"] == {"deep": {"value": "created"}}
    assert values["scalar"] == {"child": "replaced"}
    assert values["items"] == [9, 2, None, "padded"]
    assert values["fresh"] == {"1": "created"}


def test_nested_set_rejects_non_numeric_list_segments() -> None:
    """Reject dotted writes that cannot address a sequence element.

    The existing list remains unchanged after rejection.
    """
    values: dict[str, object] = {"items": [1, 2]}

    with pytest.raises(TypeError, match="numeric"):
        nested_set(values, "items.name", "invalid")


def test_nested_forget_removes_direct_and_dotted_paths() -> None:
    """Remove direct keys, nested keys, and list entries by path.

    Missing paths and scalar intermediates are ignored.
    """
    values: dict[str, object] = {
        "direct": 1,
        "user": {"name": "Ada", "tags": ["a", "b", "c"]},
        "scalar": 5,
    }

    nested_forget(values, "direct")
    nested_forget(values, "user.name")
    nested_forget(values, "user.tags.1")
    nested_forget(values, "user.missing.deep")
    nested_forget(values, "scalar.child")

    assert values == {"user": {"tags": ["a", "c"]}, "scalar": 5}
