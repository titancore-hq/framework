"""Adapt one Pydantic validation outcome to the framework API.

Native models own coercion, nested validation, and serialization.
"""

from collections.abc import Mapping
from typing import cast

from pydantic import BaseModel
from pydantic import ValidationError as BaseValidationError

from titancore.contracts.validation import Validator as ValidatorContract
from titancore.validation.exceptions import (
    OBJECT_SCHEMA_MESSAGE,
    ValidationError,
)


class Validator(ValidatorContract):
    """Inspect one eagerly evaluated application schema.

    Repeated outcome access does not rerun application validators.
    """

    def __init__(
        self,
        data: Mapping[str, object],
        schema: type[BaseModel],
        *,
        strict: bool | None = None,
    ) -> None:
        """Validate an independent top-level input mapping once.

        Args:
            data: Values supplied to the model.
            schema: Application-owned object model.
            strict: Optional override of model coercion behavior.
        """
        self._validated: dict[str, object] | None = None
        self._errors: dict[str, list[str]] = {}
        try:
            model = schema.model_validate(dict(data), strict=strict)
        except BaseValidationError as error:
            # Rejected values and native context do not belong in API errors.
            for detail in error.errors(
                include_input=False, include_context=False, include_url=False
            ):
                key = (
                    ".".join(str(part) for part in detail["loc"]) or "__root__"
                )
                self._errors.setdefault(key, []).append(detail["msg"])
        else:
            values = cast("object", model.model_dump())
            if not isinstance(values, dict):
                raise TypeError(OBJECT_SCHEMA_MESSAGE)
            # Model serialization is the only dynamically typed boundary.
            self._validated = cast("dict[str, object]", values)

    def passes(self) -> bool:
        """Determine whether the schema accepted all input.

        Returns:
            True when validated values are available.
        """
        return self._validated is not None

    def fails(self) -> bool:
        """Determine whether any schema constraint failed.

        Returns:
            True when validated values are unavailable.
        """
        return not self.passes()

    def errors(self) -> dict[str, list[str]]:
        """Read field messages without exposing mutable outcome state.

        Returns:
            Independent messages indexed by dotted field path.
        """
        return {key: messages.copy() for key, messages in self._errors.items()}

    def validated(self) -> dict[str, object]:
        """Read validated values or raise for invalid input.

        Returns:
            Validated fields serialized in Python mode.

        Raises:
            ValidationError: If the model rejected the input.
        """
        if self._validated is None:
            raise ValidationError(self._errors)
        return self._validated.copy()

    def validate(self) -> dict[str, object]:
        """Return validated values or raise the framework exception.

        Returns:
            Validated fields and schema defaults.
        """
        return self.validated()


__all__ = ["Validator"]
