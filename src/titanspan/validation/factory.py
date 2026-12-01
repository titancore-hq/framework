"""Create application validators using native model schemas.

The factory owns no model registry, rule parser, or mutable service state.
"""

from collections.abc import Mapping

from pydantic import BaseModel

from titanspan.contracts.validation import Factory as ValidationFactoryContract
from titanspan.validation.validator import Validator


class Factory(ValidationFactoryContract):
    """Create and execute one validation outcome per call.

    Applications supply Pydantic models and their constraints directly.
    """

    def make(
        self,
        data: Mapping[str, object],
        schema: type[BaseModel],
        *,
        strict: bool | None = None,
    ) -> Validator:
        """Evaluate a model and retain its outcome for inspection.

        Args:
            data: Application input values.
            schema: Application-owned object model.
            strict: Optional override of model coercion behavior.

        Returns:
            Independent validation outcome.
        """
        return Validator(data, schema, strict=strict)

    def validate(
        self,
        data: Mapping[str, object],
        schema: type[BaseModel],
        *,
        strict: bool | None = None,
    ) -> dict[str, object]:
        """Validate input and raise when any constraint fails.

        Args:
            data: Application input values.
            schema: Application-owned object model.
            strict: Optional override of model coercion behavior.

        Returns:
            Validated fields and schema defaults.
        """
        return self.make(data, schema, strict=strict).validate()


__all__ = ["Factory"]
