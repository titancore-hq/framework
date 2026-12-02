"""Expose Titancore's shared support utilities.

Expose helpers and contracts through explicit package exports.
"""

from titancore.support.arr import Arr
from titancore.support.conditionable import Conditionable
from titancore.support.env import Env
from titancore.support.exceptions import (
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
from titancore.support.helpers import collect_garbage
from titancore.support.html_string import HtmlString
from titancore.support.macroable import Macroable
from titancore.support.str import Str
from titancore.support.stringable import Stringable
from titancore.support.tappable import Tappable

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
    "collect_garbage",
]
