"""Read dotted keys from mapping-based application data.

The helper preserves explicit null values.
"""

from collections.abc import Mapping
from typing import cast


def data_get(
    data: object,
    key: str,
    default: object = None,
) -> object:
    """Traverse the given mapping by key segments.

    Args:
        data: The root mapping.
        key: A dot-separated sequence of mapping keys.
        default: Value returned when a segment is absent.

    Returns:
        The selected value or the default.
    """
    value: object = data
    for part in key.split("."):
        if not isinstance(value, Mapping):
            return default
        mapping = cast("Mapping[str, object]", value)
        if part not in mapping:
            return default
        value = mapping[part]
    return value
