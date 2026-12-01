"""Define errors raised by Titanspan support utilities.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations


class ArrayValueError(ValueError):
    """Report an array value with an unexpected type.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(
        self,
        key: object,
        expected: str,
        actual: object,
    ) -> None:
        """Create an error describing the invalid value.

        This declaration defines a documented Titanspan boundary.
        """
        self.key = key
        self.expected = expected
        self.actual_type = type(actual).__name__
        message = (
            f"Array value for key [{key}] must be {expected}, "
            f"{self.actual_type} found."
        )
        super().__init__(message)


class ArrayConversionError(ValueError):
    """Report an object that cannot be converted to array data.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self) -> None:
        """Create the standard conversion error.

        This declaration defines a documented Titanspan boundary.
        """
        super().__init__("The input cannot be represented as keyed data.")


class ArrayMutationError(TypeError):
    """Report an invalid mutable array target.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self) -> None:
        """Create the standard mutation error.

        This declaration defines a documented Titanspan boundary.
        """
        super().__init__("The selected value must be a mutable sequence.")


class InvalidSortCriterionError(TypeError):
    """Report an unsupported array sorting criterion.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self) -> None:
        """Create the standard sorting criterion error.

        This declaration defines a documented Titanspan boundary.
        """
        super().__init__(
            "Sort criteria must be paths or one-argument callables."
        )


class RandomSelectionError(ValueError):
    """Report a request for more random values than are available.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self, requested: int, available: int) -> None:
        """Create an error with the requested and available counts.

        This declaration defines a documented Titanspan boundary.
        """
        self.requested = requested
        self.available = available
        super().__init__(
            f"Requested {requested} items from {available} available."
        )


class NoMatchingArrayItemError(LookupError):
    """Report that no array item matched a predicate.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self) -> None:
        """Create the standard no-match error.

        This declaration defines a documented Titanspan boundary.
        """
        super().__init__("No matching item was found.")


class MultipleMatchingArrayItemsError(ValueError):
    """Report that more than one array item matched a predicate.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self, count: int) -> None:
        """Create an error with the number of matching items.

        This declaration defines a documented Titanspan boundary.
        """
        self.count = count
        super().__init__(f"Expected one item, found {count}.")


class MacroNotFoundError(LookupError):
    """Report that a macro name is not registered.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self, class_name: str, name: str) -> None:
        """Create an error identifying the class and macro name.

        This declaration defines a documented Titanspan boundary.
        """
        self.class_name = class_name
        self.name = name
        super().__init__(f"unknown macro [{name}] on [{class_name}].")


class InvalidMacroNameError(ValueError):
    """Report an empty or whitespace-only macro name.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self) -> None:
        """Create the standard macro-name error.

        This declaration defines a documented Titanspan boundary.
        """
        super().__init__("Macro name must not be empty.")


class InvalidMacroCallbackError(TypeError):
    """Report a non-callable macro callback or mixin result.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(self, name: str, *, factory: bool = False) -> None:
        """Create an error for the invalid callback boundary.

        This declaration defines a documented Titanspan boundary.
        """
        message = (
            f"Mixin factory [{name}] must return a callable."
            if factory
            else "Macro callback must be callable."
        )
        super().__init__(message)


class AsyncCallbackUsageError(TypeError):
    """Report an awaitable returned through a synchronous API.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(
        self,
        source: str,
        async_api: str = "an explicit async API",
    ) -> None:
        """Create a diagnostic pointing to the asynchronous counterpart.

        This declaration defines a documented Titanspan boundary.
        """
        super().__init__(
            f"Synchronous {source} returned an awaitable; use {async_api}."
        )


__all__ = [
    "ArrayConversionError",
    "ArrayMutationError",
    "ArrayValueError",
    "AsyncCallbackUsageError",
    "InvalidMacroCallbackError",
    "InvalidMacroNameError",
    "InvalidSortCriterionError",
    "MacroNotFoundError",
    "MultipleMatchingArrayItemsError",
    "NoMatchingArrayItemError",
    "RandomSelectionError",
]
