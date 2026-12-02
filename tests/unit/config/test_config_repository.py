"""Verify the in-memory configuration repository contract.

The tests cover nested reads, mutation, mapping behavior, and typed access.
"""

import pytest

from titancore.config import Repository

pytestmark = pytest.mark.unit
EXPECTED_ROOT_KEYS = 2


def test_repository_supports_dotted_and_mapping_access() -> None:
    """Read and mutate nested configuration through one repository.

    Dotted paths delegate to the shared array helper while mapping syntax
    keeps ordinary Python container behavior.
    """
    repository = Repository(
        {"app": {"name": "Titancore", "debug": False}, "items": []}
    )

    assert repository("app.name") == "Titancore"
    assert repository.get(["app.name", "missing"], "fallback") == {
        "app.name": "Titancore",
        "missing": "fallback",
    }
    assert repository.has("app.debug")

    repository.set("app.host", "localhost")
    repository.push("items", "last")
    repository.prepend("items", "first")

    assert repository["app.host"] == "localhost"
    assert repository.list("items") == ["first", "last"]
    assert "app.host" in repository
    assert len(repository) == EXPECTED_ROOT_KEYS


def test_repository_supports_batch_fallbacks_and_root_copies() -> None:
    """Read fallback mappings and keep root copies independent.

    Batch reads use one fallback per key, while ``all`` protects the root.
    """
    repository = Repository({"present": "value", "nested": {"value": 1}})

    assert repository.get({"present": "fallback", "missing": "fallback"}) == {
        "present": "value",
        "missing": "fallback",
    }

    copied = repository.all()
    copied["present"] = "changed"
    assert repository.string("present") == "value"


def test_repository_supports_mapping_mutations_and_list_defaults() -> None:
    """Mutate several paths and create lists when they are first used.

    Mapping mutation follows the same dotted path rules as scalar mutation.
    """
    repository = Repository()

    repository.set({"app.name": "Titancore", "app.debug": False})
    repository.prepend("items", "first")
    repository.push("items", "last")
    repository.push("new_items", "only")

    assert repository.string("app.name") == "Titancore"
    assert repository.boolean("app.debug") is False
    assert repository.list("items") == ["first", "last"]
    assert repository.list("new_items") == ["only"]


def test_repository_rejects_non_list_prepend_and_push_targets() -> None:
    """Reject list mutations when a path already stores another type.

    The repository should fail clearly instead of replacing user values.
    """
    repository = Repository({"items": {}})

    with pytest.raises(TypeError, match="must be a list"):
        repository.prepend("items", "first")
    with pytest.raises(TypeError, match="must be a list"):
        repository.push("items", "last")


def test_repository_supports_magic_iteration_and_missing_deletion() -> None:
    """Expose root keys through mapping methods and report missing deletes.

    Mapping syntax remains predictable for callers that need ordinary Python
    container operations alongside dotted access.
    """
    repository = Repository()
    repository["app.name"] = "Titancore"

    assert list(repository) == ["app"]
    assert repository["app.name"] == "Titancore"

    with pytest.raises(KeyError):
        del repository["missing"]


def test_repository_requires_a_value_for_missing_typed_paths() -> None:
    """Raise a key error when a typed path has no configured value.

    Typed accessors only use a default when the caller supplies one.
    """
    repository = Repository()

    with pytest.raises(KeyError):
        repository.string("missing")


def test_repository_preserves_null_values_and_deletes_paths() -> None:
    """Distinguish an explicit null from a missing configuration path.

    Deleting the path should remove it without treating the null as absent.
    """
    repository = Repository({"app": {"nullable": None}})

    assert repository.has("app.nullable")
    assert repository.get("app.nullable") is None

    del repository["app.nullable"]

    assert not repository.has("app.nullable")
    with pytest.raises(KeyError):
        _ = repository["app.nullable"]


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
def test_repository_typed_accessors_reject_wrong_types(
    method: str,
    value: object,
) -> None:
    """Reject values whose exact types do not match the accessor.

    Typed accessors must not coerce values into the requested type.
    """
    repository = Repository({"value": value})

    with pytest.raises(TypeError):
        getattr(repository, method)("value")
