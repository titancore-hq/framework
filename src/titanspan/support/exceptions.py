"""Define errors raised by Titanspan support utilities.

These errors cover invalid inputs and unsupported callback behavior.
"""

from __future__ import annotations


class ArrayValueError(ValueError):
    """Report an array value with an unexpected type.

    The invalid value is identified by key and type.
    """

    def __init__(
        self,
        key: object,
        expected: str,
        actual: object,
    ) -> None:
        """Create an error describing the invalid value.

        Args:
            actual: Received value whose type appears in the diagnostic.
            expected: Description of the accepted value type.
            key: Key used to look up the value.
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

    Keyed representations are required for conversion.
    """

    def __init__(self) -> None:
        """Create the standard conversion error.

        The input cannot be represented as keyed data.
        """
        super().__init__("The input cannot be represented as keyed data.")


class ArrayMutationError(TypeError):
    """Report an invalid mutable array target.

    Mutation requires a mutable sequence.
    """

    def __init__(self) -> None:
        """Create the standard mutation error.

        The selected value cannot be modified as a sequence.
        """
        super().__init__("The selected value must be a mutable sequence.")


class InvalidSortCriterionError(TypeError):
    """Report an unsupported array sorting criterion.

    Criteria are evaluated against each value being sorted.
    """

    def __init__(self) -> None:
        """Create the standard sorting criterion error.

        Sorting accepts paths and one-argument callables.
        """
        super().__init__(
            "Sort criteria must be paths or one-argument callables."
        )


class RandomSelectionError(ValueError):
    """Report a request for more random values than are available.

    Both counts are available to the caller.
    """

    def __init__(self, requested: int, available: int) -> None:
        """Create an error with the requested and available counts.

        Args:
            requested: Number of items requested.
            available: Number of items available for selection.
        """
        self.requested = requested
        self.available = available
        super().__init__(
            f"Requested {requested} items from {available} available."
        )


class NoMatchingArrayItemError(LookupError):
    """Report that no array item matched a predicate.

    The lookup requires at least one matching item.
    """

    def __init__(self) -> None:
        """Create the standard no-match error.

        No value satisfies the supplied predicate.
        """
        super().__init__("No matching item was found.")


class MultipleMatchingArrayItemsError(ValueError):
    """Report that more than one array item matched a predicate.

    The number of matches is available to the caller.
    """

    def __init__(self, count: int) -> None:
        """Create an error with the number of matching items.

        Args:
            count: Number of items that matched.
        """
        self.count = count
        super().__init__(f"Expected one item, found {count}.")


class MacroNotFoundError(LookupError):
    """Report that a macro name is not registered.

    The class and missing name are available to the caller.
    """

    def __init__(self, class_name: str, name: str) -> None:
        """Create an error identifying the class and macro name.

        Args:
            class_name: Class that owns the macro registry.
            name: Name used to select or register the requested item.
        """
        self.class_name = class_name
        self.name = name
        super().__init__(f"unknown macro [{name}] on [{class_name}].")


class InvalidMacroNameError(ValueError):
    """Report an empty or whitespace-only macro name.

    The name is validated before registration.
    """

    def __init__(self) -> None:
        """Create the standard macro-name error.

        Names must contain at least one non-whitespace character.
        """
        super().__init__("Macro name must not be empty.")


class InvalidMacroCallbackError(TypeError):
    """Report a non-callable macro callback or mixin result.

    Both registered callbacks and results from mixin factories must be callable.
    """

    def __init__(self, name: str, *, factory: bool = False) -> None:
        """Create an error for the invalid callback boundary.

        Args:
            factory: Whether the invalid result came from a mixin factory.
            name: Name used to select or register the requested item.
        """
        message = (
            f"Mixin factory [{name}] must return a callable."
            if factory
            else "Macro callback must be callable."
        )
        super().__init__(message)


class AsyncCallbackUsageError(TypeError):
    """Report an awaitable returned through a synchronous API.

    The diagnostic names the asynchronous API for the operation.
    """

    def __init__(
        self,
        source: str,
        async_api: str = "an explicit async API",
    ) -> None:
        """Create a diagnostic pointing to the asynchronous counterpart.

        Args:
            source: Callback or operation that returned the awaitable.
            async_api: Suggested asynchronous entry point.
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
