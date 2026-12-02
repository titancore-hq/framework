"""Define expected validation failures at the application boundary.

Field messages omit native rejected-input and error-context metadata.
"""

from collections.abc import Mapping, Sequence

INVALID_DATA_MESSAGE = "The given data was invalid."
OBJECT_SCHEMA_MESSAGE = "Validation schemas must serialize to a mapping."


class ValidationError(ValueError):
    """Carry field messages for invalid application input.

    HTTP response formatting belongs to the HTTP kernel.
    """

    def __init__(self, errors: Mapping[str, Sequence[str]]) -> None:
        """Retain independent copies of the field messages.

        Args:
            errors: Messages indexed by dotted field path.
        """
        super().__init__(INVALID_DATA_MESSAGE)
        self._errors = {key: list(messages) for key, messages in errors.items()}

    def errors(self) -> dict[str, list[str]]:
        """Read field messages without exposing internal mutable state.

        Returns:
            Independent message lists indexed by dotted field path.
        """
        return {key: messages.copy() for key, messages in self._errors.items()}


__all__ = ["ValidationError"]
