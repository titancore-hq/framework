"""Resolve nested values over plain mappings and sequences.

Dot paths traverse mappings by key and sequences by numeric segment,
mirroring repository and request-input access conventions without a
general-purpose array utility API.
"""

from collections.abc import Mapping, MutableMapping, Sequence
from typing import cast

_MISSING = object()


def _read_child(value: object, key: str) -> object:
    """Read one direct child of a mapping or sequence.

    Args:
        value: Candidate mapping or sequence.
        key: Direct key or numeric sequence segment.

    Returns:
        The child value, or the missing sentinel when absent.
    """
    if isinstance(value, Mapping):
        mapping = cast("Mapping[str, object]", value)
        return mapping.get(key, _MISSING)
    if (
        isinstance(value, Sequence)
        and not isinstance(value, (str, bytes, bytearray))
        and key.isdecimal()
    ):
        sequence = cast("Sequence[object]", value)
        index = int(key)
        if index < len(sequence):
            return sequence[index]
    return _MISSING


def _sequence_index(key: str) -> int | None:
    """Parse a non-negative sequence index from a path segment.

    Args:
        key: Path segment to parse.

    Returns:
        The index, or ``None`` when the segment is not numeric.
    """
    return int(key) if key.isdecimal() else None


def _write_child(parent: object, key: str, value: object) -> None:
    """Write a child to a mutable mapping or list.

    Args:
        parent: Mutable container receiving the value.
        key: Mapping key or numeric sequence segment.
        value: Value to store.

    Raises:
        TypeError: If the parent is not mutable or the segment cannot
            address a sequence element.
    """
    if isinstance(parent, MutableMapping):
        cast("MutableMapping[str, object]", parent)[key] = value
        return
    if isinstance(parent, list):
        items = cast("list[object]", parent)
        index = _sequence_index(key)
        if index is None:
            message = "Sequence paths require numeric keys."
            raise TypeError(message)
        while len(items) <= index:
            items.append(None)
        items[index] = value
        return
    message = "The target must be a mutable mapping or sequence."
    raise TypeError(message)


def _delete_child(parent: object, key: str) -> None:
    """Delete a child from a mutable mapping or list when present.

    Args:
        parent: Mutable container to update.
        key: Mapping key or numeric sequence segment.
    """
    if isinstance(parent, MutableMapping):
        cast("MutableMapping[str, object]", parent).pop(key, None)
        return
    if isinstance(parent, list):
        items = cast("list[object]", parent)
        index = _sequence_index(key)
        if index is not None and index < len(items):
            del items[index]


def nested_get(values: object, key: str, default: object = None) -> object:
    """Read a direct or dot-addressed nested value.

    Args:
        values: Source mapping or sequence.
        key: Direct key or dotted path.
        default: Value or zero-argument callable for absent paths.

    Returns:
        The matching value or the resolved default.
    """
    direct = _read_child(values, key)
    if direct is not _MISSING:
        return direct
    current: object = values
    for segment in key.split("."):
        current = _read_child(current, segment)
        if current is _MISSING:
            return default() if callable(default) else default
    return current


def nested_has(values: object, key: str) -> bool:
    """Determine whether a direct or dotted path exists.

    Args:
        values: Source mapping or sequence.
        key: Direct key or dotted path.

    Returns:
        Whether every path segment exists, even for ``None`` values.
    """
    if _read_child(values, key) is not _MISSING:
        return True
    current: object = values
    for segment in key.split("."):
        current = _read_child(current, segment)
        if current is _MISSING:
            return False
    return True


def nested_set(values: dict[str, object], key: str, value: object) -> None:
    """Set a dot-addressed value, creating intermediate containers.

    Args:
        values: Mutable root mapping to update.
        key: Dotted path to assign.
        value: Value to store at the path.
    """
    segments = key.split(".")
    current: object = values
    for segment in segments[:-1]:
        child = _read_child(current, segment)
        if not isinstance(child, (MutableMapping, list)):
            replacement: dict[str, object] = {}
            _write_child(current, segment, replacement)
            current = replacement
        else:
            current = cast("object", child)
    _write_child(current, segments[-1], value)


def nested_forget(values: dict[str, object], key: str) -> None:
    """Remove a direct or dot-addressed path from a mutable mapping.

    Args:
        values: Mutable root mapping to update.
        key: Direct key or dotted path to remove.
    """
    if key in values:
        del values[key]
        return
    segments = key.split(".")
    current: object = values
    for segment in segments[:-1]:
        current = _read_child(current, segment)
        if current is _MISSING:
            return
    _delete_child(current, segments[-1])


__all__ = [
    "nested_forget",
    "nested_get",
    "nested_has",
    "nested_set",
]
