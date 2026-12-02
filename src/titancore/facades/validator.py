"""Expose validation through the current application's factory.

The facade owns no schemas or validation outcomes.
"""

from collections.abc import Mapping
from typing import cast

from pydantic import BaseModel

from titancore.contracts.validation import Factory as ValidationFactoryContract
from titancore.contracts.validation import Validator as ValidatorContract
from titancore.facades.app import App


class Validator:
    """Forward validation to the application-owned factory.

    All rule interpretation remains with Pydantic models.
    """

    @classmethod
    def factory(cls) -> ValidationFactoryContract:
        """Resolve the selected application's validation factory.

        Returns:
            Configured validation service.
        """
        return cast(
            "ValidationFactoryContract", App.make(ValidationFactoryContract)
        )

    @classmethod
    def make(
        cls,
        data: Mapping[str, object],
        schema: type[BaseModel],
        *,
        strict: bool | None = None,
    ) -> ValidatorContract:
        """Create an inspectable validation outcome.

        Args:
            data: Application input values.
            schema: Application-owned object model.
            strict: Optional override of model coercion behavior.

        Returns:
            Independent validation outcome.
        """
        return cls.factory().make(data, schema, strict=strict)

    @classmethod
    def validate(
        cls,
        data: Mapping[str, object],
        schema: type[BaseModel],
        *,
        strict: bool | None = None,
    ) -> dict[str, object]:
        """Validate input and raise for failed constraints.

        Args:
            data: Application input values.
            schema: Application-owned object model.
            strict: Optional override of model coercion behavior.

        Returns:
            Validated fields and schema defaults.
        """
        return cls.factory().validate(data, schema, strict=strict)


__all__ = ["Validator"]
