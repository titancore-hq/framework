"""Describe the application-facing validation outcome.

Pydantic owns schema interpretation and validation mechanics.
"""

from typing import Protocol


class Validator(Protocol):
    """Inspect one validation result and retrieve validated values.

    Invalid outcomes cannot expose partially validated data.
    """

    def passes(self) -> bool:
        """Determine whether all schema constraints passed.

        Returns:
            True for a valid outcome.
        """
        ...

    def fails(self) -> bool:
        """Determine whether any schema constraints failed.

        Returns:
            True for an invalid outcome.
        """
        ...

    def errors(self) -> dict[str, list[str]]:
        """Read field messages indexed by dotted path.

        Returns:
            Independent copies of validation messages.
        """
        ...

    def validated(self) -> dict[str, object]:
        """Retrieve values validated and serialized by the schema.

        Returns:
            Validated fields and schema defaults.
        """
        ...

    def validate(self) -> dict[str, object]:
        """Raise for invalid input or return validated values.

        Returns:
            Validated fields and schema defaults.
        """
        ...


__all__ = ["Validator"]
