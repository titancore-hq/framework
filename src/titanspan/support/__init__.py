"""Expose Titanspan's shared support utilities.

Expose helpers and contracts through explicit package exports.
"""

from titanspan.support.arr import Arr
from titanspan.support.conditionable import Conditionable
from titanspan.support.env import Env
from titanspan.support.exceptions import (
    ArrayConversionError,
    ArrayMutationError,
    ArrayValueError,
    AsyncCallbackUsageError,
    InvalidMacroCallbackError,
    InvalidMacroNameError,
    InvalidSortCriterionError,
    MacroNotFoundError,
    MultipleMatchingArrayItemsError,
    NoMatchingArrayItemError,
    RandomSelectionError,
)
from titanspan.support.html_string import HtmlString
from titanspan.support.macroable import Macroable
from titanspan.support.str import Str
from titanspan.support.stringable import Stringable
from titanspan.support.tappable import Tappable

__all__ = [
    "Arr",
    "ArrayConversionError",
    "ArrayMutationError",
    "ArrayValueError",
    "AsyncCallbackUsageError",
    "Conditionable",
    "Env",
    "HtmlString",
    "InvalidMacroCallbackError",
    "InvalidMacroNameError",
    "InvalidSortCriterionError",
    "MacroNotFoundError",
    "Macroable",
    "MultipleMatchingArrayItemsError",
    "NoMatchingArrayItemError",
    "RandomSelectionError",
    "Str",
    "Stringable",
    "Tappable",
]
