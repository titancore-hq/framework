"""Normalize heterogeneous values for deterministic ordering.

Array operations delegate key construction to this module.
"""

from __future__ import annotations

import locale
import re
from decimal import Decimal, InvalidOperation

SORT_REGULAR = 0
SORT_NUMERIC = 1
SORT_STRING = 2
SORT_LOCALE_STRING = 5
SORT_NATURAL = 6
SORT_FLAG_CASE = 8


def _natural_sort_value(value: str, case_sensitive: bool) -> str:
    """Normalize a string into a natural, numerically aware key.

    Args:
        value: The input text.
        case_sensitive: Whether letter case affects the result.

    Returns:
        A stable string key with digit runs ordered by numeric magnitude.
    """
    normalized: list[str] = []
    for segment in re.split(r"(\d+)", value):
        if segment.isdecimal():
            normalized.append(f"0{len(segment):020d}{segment}")
        else:
            text = segment if case_sensitive else segment.casefold()
            normalized.append(f"1{text}")
    return "".join(normalized)


def _decimal_sort_value(value: object) -> Decimal:
    """Convert a value to a finite decimal sort key.

    Args:
        value: The source value.

    Returns:
        Its decimal value, or zero for invalid and non-finite inputs.
    """
    text = ("1" if value else "0") if isinstance(value, bool) else str(value)
    try:
        result = Decimal(text)
    except InvalidOperation:
        return Decimal(0)
    return result if result.is_finite() else Decimal(0)


def _text_sort_value(
    value: object,
    mode: int,
    case_sensitive: bool,
) -> str:
    """Convert a value to the selected string ordering key.

    Args:
        value: The source value.
        mode: The configured string sorting mode.
        case_sensitive: Whether letter case affects the result.

    Returns:
        A normalized string sort key.
    """
    text = str(value)
    if mode == SORT_LOCALE_STRING:
        return locale.strxfrm(text)
    if mode == SORT_NATURAL:
        return _natural_sort_value(text, case_sensitive)
    return text if case_sensitive else text.casefold()


def _sort_representation(
    value: object,
    options: int,
) -> tuple[int, Decimal | str]:
    """Return a comparable category and normalized sort value.

    Args:
        value: The value to normalize.
        options: A sort mode and its flags.

    Returns:
        A stable category and typed payload pair.
    """
    mode = options & ~SORT_FLAG_CASE
    case_sensitive = not bool(options & SORT_FLAG_CASE)
    if mode == SORT_NUMERIC:
        return 0, _decimal_sort_value(value)
    if mode in (SORT_STRING, SORT_LOCALE_STRING, SORT_NATURAL):
        return 1, _text_sort_value(value, mode, case_sensitive)
    if value is None:
        return 4, ""
    if isinstance(value, (bool, int, float, Decimal)):
        decimal_value = _decimal_sort_value(value)
        if decimal_value.is_finite():
            return 0, decimal_value
    if isinstance(value, str):
        return 1, value
    if isinstance(value, bytes):
        return 2, value.hex()
    return 3, repr(value)


class SortOrder:
    """Provide deterministic ordering for heterogeneous Python values.

    Numeric, string, byte, missing, and other values occupy stable type
    categories. This avoids coercive comparisons while supporting Python
    collections that mix otherwise incomparable values.
    """

    def __init__(
        self,
        value: object,
        descending: bool,
        options: int = SORT_REGULAR,
    ) -> None:
        """Create an ordering key for one value.

        Args:
            value: The value used as a sort key.
            descending: Whether the key sorts in reverse order.
            options: A sort mode and case flag.
        """
        self.descending = descending
        self.category, self.value = _sort_representation(value, options)

    def __lt__(self, other: SortOrder, /) -> bool:
        """Compare two sort keys using category and normalized values.

        Args:
            other: The other normalized sort key.

        Returns:
            Whether this key sorts before ``other``.
        """
        if self.category != other.category:
            result = self.category < other.category
            return not result if self.descending else result
        match self.value, other.value:
            case Decimal() as left, Decimal() as right:
                result = left < right
            case str() as left, str() as right:
                result = left < right
            case _:
                return False
        if self.value == other.value:
            return False
        return not result if self.descending else result


__all__ = [
    "SORT_FLAG_CASE",
    "SORT_LOCALE_STRING",
    "SORT_NATURAL",
    "SORT_NUMERIC",
    "SORT_REGULAR",
    "SORT_STRING",
    "SortOrder",
]
