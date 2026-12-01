"""Verify validation delegates constraints and transformations to Pydantic.

The framework only adapts outcomes and field error locations.
"""

from typing import ClassVar, Self

import pytest
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_serializer,
    model_validator,
)

from titanspan.validation import Factory, ValidationError

pytestmark = pytest.mark.unit
MINIMUM_AGE = 18


class Profile(BaseModel):
    """Declare application constraints using Pydantic fields.

    Unknown keys use Pydantic's default ignore policy.
    """

    name: str = Field(min_length=2)
    age: int = Field(ge=MINIMUM_AGE)
    active: bool = True


def test_success_returns_only_schema_values_and_defaults() -> None:
    """Delegate coercion, defaults, and unknown fields to the schema.

    The returned mapping contains validated values rather than raw input.
    """
    validator = Factory().make(
        {"name": "Ada", "age": "21", "untrusted": "omit"}, Profile
    )
    assert validator.passes()
    assert not validator.fails()
    assert validator.errors() == {}
    assert validator.validated() == {"name": "Ada", "age": 21, "active": True}
    assert validator.validate() == validator.validated()


def test_errors_and_exception_have_field_messages() -> None:
    """Return field errors without rejected input or native error metadata.

    An invalid validator cannot supply partially validated values.
    """
    validator = Factory().make({"name": "x", "age": "private-value"}, Profile)
    assert validator.fails()
    assert not validator.passes()
    errors = validator.errors()
    assert set(errors) == {"name", "age"}
    assert "private-value" not in repr(errors)
    errors["name"].clear()
    assert validator.errors()["name"]
    with pytest.raises(ValidationError) as failure:
        validator.validated()
    assert str(failure.value) == "The given data was invalid."
    assert failure.value.errors() == validator.errors()
    copy = failure.value.errors()
    copy.clear()
    assert failure.value.errors()
    with pytest.raises(ValidationError):
        validator.validate()


def test_nested_list_errors_use_dotted_paths() -> None:
    """Preserve nested field and list item locations.

    Pydantic owns the validation of each nested model.
    """

    class Group(BaseModel):
        """Require a list of constrained member profiles.

        Each member uses the same declared profile schema.
        """

        members: list[Profile]

    validator = Factory().make({"members": [{"name": "x", "age": 1}]}, Group)
    assert set(validator.errors()) == {"members.0.name", "members.0.age"}


def test_strict_mode_and_model_configuration() -> None:
    """Respect native strictness and application model configuration.

    Explicit strictness overrides Pydantic's normal coercion behavior.
    """
    with pytest.raises(ValidationError):
        Factory().validate({"name": "Ada", "age": "21"}, Profile, strict=True)

    class StrictProfile(Profile):
        """Forbid fields outside the declared schema.

        Application-owned model configuration remains authoritative.
        """

        model_config = ConfigDict(extra="forbid")

    validator = Factory().make(
        {"name": "Ada", "age": 21, "extra": True}, StrictProfile
    )
    assert set(validator.errors()) == {"extra"}


def test_validation_runs_application_callbacks_once() -> None:
    """Evaluate custom validators once for each created validator.

    Outcome inspection does not repeat application side effects.
    """

    class Normalized(BaseModel):
        """Normalize text through the native field validator API.

        A counter tracks actual execution rather than mock calls.
        """

        value: str
        calls: ClassVar[int] = 0

        @field_validator("value")
        @classmethod
        def normalize(cls, value: str) -> str:
            """Strip application text and record the validation call.

            Args:
                value: Application input.

            Returns:
                Normalized text.
            """
            cls.calls += 1
            return value.strip()

    validator = Factory().make({"value": " text "}, Normalized)
    assert validator.passes()
    assert validator.validated() == {"value": "text"}
    assert validator.validate() == {"value": "text"}
    assert Normalized.calls == 1


def test_model_errors_have_a_root_location() -> None:
    """Keep model-level constraints in a defined root error entry.

    Custom validators remain Pydantic application code.
    """

    class Matching(BaseModel):
        """Require two application values to agree.

        The native model validator enforces the relationship.
        """

        first: str
        second: str

        @model_validator(mode="after")
        def matching(self) -> Self:
            """Reject mismatched values with a public application message.

            Returns:
                This validated model.
            """
            if self.first != self.second:
                message = "Values must match."
                raise ValueError(message)
            return self

    validator = Factory().make({"first": "one", "second": "two"}, Matching)
    assert set(validator.errors()) == {"__root__"}
    assert Factory().validate(
        {"first": "same", "second": "same"}, Matching
    ) == {"first": "same", "second": "same"}


def test_non_mapping_serialization_is_rejected() -> None:
    """Reject schemas whose serializers replace the object mapping.

    Framework validated data is always a mapping of field values.
    """

    class ScalarOutput(BaseModel):
        """Serialize an object as a scalar through the native decorator.

        This shape is outside the framework field-mapping boundary.
        """

        value: str

        @model_serializer
        def scalar(self) -> str:
            """Return a scalar instead of field data.

            Returns:
                The scalar field value.
            """
            return self.value

    with pytest.raises(TypeError, match="mapping"):
        Factory().validate({"value": "scalar"}, ScalarOutput)
