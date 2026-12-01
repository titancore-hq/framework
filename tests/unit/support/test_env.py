"""Verify the typed in-memory environment repository.

This declaration defines a documented Titanspan boundary.
"""

import pytest

from titanspan.support import Env

pytestmark = pytest.mark.unit


def test_environment_repository_supports_batch_and_mapping_access() -> None:
    """Read and write scalar and collection values without aliasing all data.

    This declaration defines a documented Titanspan boundary.
    """
    values = Env({"name": "Titanspan", "enabled": True})

    assert values.has("name")
    assert values.get("missing", "fallback") == "fallback"
    assert values.get(["name", "missing"], "fallback") == {
        "name": "Titanspan",
        "missing": "fallback",
    }
    assert values.get({"name": "fallback", "other": 3}) == {
        "name": "Titanspan",
        "other": 3,
    }

    snapshot = values.all()
    snapshot["name"] = "changed"
    assert values.string("name") == "Titanspan"


def test_environment_repository_preserves_none_and_list_mutations() -> None:
    """Distinguish explicit null values and validate list mutations.

    This declaration defines a documented Titanspan boundary.
    """
    values = Env({"nullable": None})

    assert values.has("nullable")
    assert values.get("nullable") is None
    values.push("items", "last")
    values.prepend("items", "first")
    assert values.list("items") == ["first", "last"]

    values.set("invalid", "text")
    with pytest.raises(TypeError):
        values.push("invalid", "item")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("true", True),
        ("(TRUE)", True),
        ("false", False),
        ("empty", ""),
        ("(null)", None),
        ("plain", "plain"),
    ],
)
def test_normalise_converts_reserved_environment_values(
    value: str,
    expected: object,
) -> None:
    """Normalize dotenv sentinels while preserving ordinary text.

    This declaration defines a documented Titanspan boundary.
    """
    assert Env.normalise(value) == expected


@pytest.mark.parametrize(
    ("method", "value"),
    [
        ("string", 3),
        ("integer", True),
        ("float", 3),
        ("boolean", "yes"),
        ("list", {}),
        ("dict", []),
    ],
)
def test_typed_accessors_reject_wrong_exact_types(
    method: str,
    value: object,
) -> None:
    """Reject values that do not have the requested built-in type.

    This declaration defines a documented Titanspan boundary.
    """
    values = Env({"value": value})

    with pytest.raises(TypeError):
        getattr(values, method)("value")


def test_typed_accessors_raise_for_missing_values_without_defaults() -> None:
    """Require an explicit default for missing typed values.

    This declaration defines a documented Titanspan boundary.
    """
    with pytest.raises(KeyError):
        Env().integer("missing")
