"""Describe application validator construction.

Models retain their native constraints, aliases, and configuration.
"""

from collections.abc import Mapping
from typing import Protocol

from pydantic import BaseModel

from titancore.contracts.validation.validator import Validator


class Factory(Protocol):
    """Create validators from application Pydantic models.

    This boundary introduces no alternate rule language.
    """

    def make(
        self,
        data: Mapping[str, object],
        schema: type[BaseModel],
        *,
        strict: bool | None = None,
    ) -> Validator:
        """Validate input once and retain its outcome.

        Args:
            data: Input values to validate.
            schema: Application-owned object model.
            strict: Optional override of model coercion behavior.

        Returns:
            Inspectable validation outcome.
        """
        ...

    def validate(
        self,
        data: Mapping[str, object],
        schema: type[BaseModel],
        *,
        strict: bool | None = None,
    ) -> dict[str, object]:
        """Validate input and raise for invalid values.

        Args:
            data: Input values to validate.
            schema: Application-owned object model.
            strict: Optional override of model coercion behavior.

        Returns:
            Validated fields and schema defaults.
        """
        ...


__all__ = ["Factory"]
