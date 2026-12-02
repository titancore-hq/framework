"""Verify safe environment references in declarative configuration.

Only scalar defaults are accepted and values remain application scoped.
"""

import pytest
from yaml.constructor import ConstructorError

from titancore.config.yaml_loader import YamlLoader
from titancore.support import Env

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("default", "value", "expected"),
    [
        ("8", "12", 12),
        ("1.5", "2.5", 2.5),
        ("false", True, True),
        ('"fallback"', "hello", "hello"),
        ("null", "provided", "provided"),
    ],
)
def test_environment_types(
    default: str, value: object, expected: object
) -> None:
    """Apply the scalar default's type to a configured value.

    Args:
        default: YAML default value.
        value: Already normalized environment value.
        expected: Expected resolved value.
    """
    loader = YamlLoader(
        f"value: !env [SETTING, {default}]", Env({"SETTING": value})
    )
    try:
        assert loader.get_single_data() == {"value": expected}
    finally:
        loader.dispose()


@pytest.mark.parametrize(
    "source",
    [
        "value: !env [MISSING, 8]",
        "value: !env [MISSING, null]",
    ],
)
def test_environment_defaults(source: str) -> None:
    """Use the declared default when the variable is absent.

    Args:
        source: YAML source with an unset environment reference.
    """
    loader = YamlLoader(source, Env())
    try:
        assert loader.get_single_data() == {
            "value": 8 if "8" in source else None
        }
    finally:
        loader.dispose()


@pytest.mark.parametrize(
    ("source", "error"),
    [
        ("!env NAME", TypeError),
        ("!env [NAME]", ValueError),
        ("!env [1, null]", ValueError),
        ("!env [NAME, {}]", ValueError),
        ("!env [NAME, false]", TypeError),
        ("!env [NAME, 8]", ValueError),
        ("!!python/object:builtins.object {}", ConstructorError),
    ],
)
def test_reject_invalid_reference(source: str, error: type[Exception]) -> None:
    """Fail closed on malformed directives and unsafe YAML tags.

    Args:
        source: Invalid YAML configuration.
        error: Expected parsing or conversion failure.
    """
    loader = YamlLoader(source, Env({"NAME": "invalid"}))
    try:
        with pytest.raises(error):
            loader.get_single_data()
    finally:
        loader.dispose()
