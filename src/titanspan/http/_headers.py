"""Validate HTTP header fields at native input boundaries.

The response and configuration layers share this narrow validator.
"""

_INVALID_HEADER_NAME_ERROR = "Header name contains unsupported characters."
_INVALID_HEADER_VALUE_ERROR = "Header values must not contain line breaks."
_HEADER_NAME_CHARS = frozenset(
    "!#$%&'*+-.^_`|~0123456789abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
)


def validate_header(name: str, value: str) -> None:
    """Reject header names and values that can inject new header lines.

    Args:
        name: Header field name.
        value: Header field value.

    Raises:
        ValueError: If either value is malformed or contains line controls.
    """
    if not name or any(char not in _HEADER_NAME_CHARS for char in name):
        raise ValueError(_INVALID_HEADER_NAME_ERROR)
    if "\r" in value or "\n" in value:
        raise ValueError(_INVALID_HEADER_VALUE_ERROR)


__all__ = ["validate_header"]
