"""Expose Validation operations through the active Dishka scope.

The facade delegates to one application-owned ValidationService.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from titanspan.container.injection import current_scope
from titanspan.contracts.validation import ValidationService

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from typing_extensions import TypeForm

    from titanspan.contracts.http import HttpRequest
    from titanspan.contracts.validation import (
        AsyncValidationRule,
        ValidationResult,
        ValidationRule,
    )


class Validation:
    """Resolve explicit validation operations from the current scope.

    Methods mirror the validation contract for discoverable typed access.
    """

    service_contract = ValidationService

    @staticmethod
    def resolve_service() -> ValidationService:
        """Resolve the application-owned validator from Dishka.

        Returns:
            The same Validation service available through dependency injection.
        """
        return current_scope().native.get_sync(ValidationService)

    @staticmethod
    def validate[OutputT](  # noqa: PLR0913
        value: object,
        schema: TypeForm[OutputT],
        *,
        strict: bool | None = None,
        from_attributes: bool | None = None,
        context: Mapping[str, object] | None = None,
        rules: Sequence[ValidationRule] = (),
        messages: Mapping[str, str] | None = None,
        attribute_labels: Mapping[str, str] | None = None,
        stop_on_first_error: bool = False,
    ) -> OutputT:
        """Validate one value synchronously through the active service.

        Args:
            value: Untrusted mapping or Python object.
            schema: Python or Pydantic-supported schema declaration.
            strict: Optional per-call coercion policy.
            from_attributes: Optional object-attribute extraction policy.
            context: Context passed to schema validators.
            rules: Ordered application rules after schema validation.
            messages: Error-code or field-path message overrides.
            attribute_labels: Display names keyed by dotted field path.
            stop_on_first_error: Stop custom checks at the first failure.

        Returns:
            Typed schema output.
        """
        return Validation.resolve_service().validate(
            value,
            schema,
            strict=strict,
            from_attributes=from_attributes,
            context=context,
            rules=rules,
            messages=messages,
            attribute_labels=attribute_labels,
            stop_on_first_error=stop_on_first_error,
        )

    @staticmethod
    async def validate_async[OutputT](  # noqa: PLR0913
        value: object,
        schema: TypeForm[OutputT],
        *,
        strict: bool | None = None,
        from_attributes: bool | None = None,
        context: Mapping[str, object] | None = None,
        rules: Sequence[ValidationRule] = (),
        async_rules: Sequence[AsyncValidationRule] = (),
        messages: Mapping[str, str] | None = None,
        attribute_labels: Mapping[str, str] | None = None,
        stop_on_first_error: bool = False,
    ) -> OutputT:
        """Validate values with explicit asynchronous application rules.

        Args:
            value: Untrusted mapping or Python object.
            schema: Python or Pydantic-supported schema declaration.
            strict: Optional per-call coercion policy.
            from_attributes: Optional object-attribute extraction policy.
            context: Context passed to schema validators.
            rules: Ordered synchronous application rules.
            async_rules: Ordered asynchronous application rules.
            messages: Error-code or field-path message overrides.
            attribute_labels: Display names keyed by dotted field path.
            stop_on_first_error: Stop custom checks at the first failure.

        Returns:
            Typed schema output.
        """
        return await Validation.resolve_service().validate_async(
            value,
            schema,
            strict=strict,
            from_attributes=from_attributes,
            context=context,
            rules=rules,
            async_rules=async_rules,
            messages=messages,
            attribute_labels=attribute_labels,
            stop_on_first_error=stop_on_first_error,
        )

    @staticmethod
    async def apply_rules_async[DataT](
        value: DataT,
        *,
        rules: Sequence[ValidationRule] = (),
        async_rules: Sequence[AsyncValidationRule] = (),
        messages: Mapping[str, str] | None = None,
        attribute_labels: Mapping[str, str] | None = None,
        stop_on_first_error: bool = False,
    ) -> DataT:
        """Apply checks to data accepted by an upstream schema boundary.

        Args:
            value: Typed value produced by a schema validation boundary.
            rules: Ordered synchronous application rules.
            async_rules: Ordered asynchronous application rules.
            messages: Error-code or field-path message overrides.
            attribute_labels: Display labels keyed by dotted field path.
            stop_on_first_error: Stop after the first failed rule.

        Returns:
            The same typed value after all rules pass.
        """
        return await Validation.resolve_service().apply_rules_async(
            value,
            rules=rules,
            async_rules=async_rules,
            messages=messages,
            attribute_labels=attribute_labels,
            stop_on_first_error=stop_on_first_error,
        )

    @staticmethod
    def make[OutputT](  # noqa: PLR0913
        value: object,
        schema: TypeForm[OutputT],
        *,
        strict: bool | None = None,
        from_attributes: bool | None = None,
        context: Mapping[str, object] | None = None,
        rules: Sequence[ValidationRule] = (),
        messages: Mapping[str, str] | None = None,
        attribute_labels: Mapping[str, str] | None = None,
        stop_on_first_error: bool = False,
    ) -> ValidationResult[OutputT]:
        """Return typed data or safe issues without raising failures.

        Args:
            value: Untrusted mapping or Python object.
            schema: Python or Pydantic-supported schema declaration.
            strict: Optional per-call coercion policy.
            from_attributes: Optional object-attribute extraction policy.
            context: Context passed to schema validators.
            rules: Ordered synchronous application rules.
            messages: Error-code or field-path message overrides.
            attribute_labels: Display names keyed by dotted field path.
            stop_on_first_error: Stop custom checks at the first failure.

        Returns:
            An immutable result containing typed data or safe issues.
        """
        return Validation.resolve_service().make(
            value,
            schema,
            strict=strict,
            from_attributes=from_attributes,
            context=context,
            rules=rules,
            messages=messages,
            attribute_labels=attribute_labels,
            stop_on_first_error=stop_on_first_error,
        )

    @staticmethod
    async def make_async[OutputT](  # noqa: PLR0913
        value: object,
        schema: TypeForm[OutputT],
        *,
        strict: bool | None = None,
        from_attributes: bool | None = None,
        context: Mapping[str, object] | None = None,
        rules: Sequence[ValidationRule] = (),
        async_rules: Sequence[AsyncValidationRule] = (),
        messages: Mapping[str, str] | None = None,
        attribute_labels: Mapping[str, str] | None = None,
        stop_on_first_error: bool = False,
    ) -> ValidationResult[OutputT]:
        """Return async validation results without raising rule failures.

        Args:
            value: Untrusted mapping or Python object.
            schema: Python or Pydantic-supported schema declaration.
            strict: Optional per-call coercion policy.
            from_attributes: Optional object-attribute extraction policy.
            context: Context passed to schema validators.
            rules: Ordered synchronous application rules.
            async_rules: Ordered asynchronous application rules.
            messages: Error-code or field-path message overrides.
            attribute_labels: Display names keyed by dotted field path.
            stop_on_first_error: Stop custom checks at the first failure.

        Returns:
            An immutable result containing typed data or safe issues.
        """
        return await Validation.resolve_service().make_async(
            value,
            schema,
            strict=strict,
            from_attributes=from_attributes,
            context=context,
            rules=rules,
            async_rules=async_rules,
            messages=messages,
            attribute_labels=attribute_labels,
            stop_on_first_error=stop_on_first_error,
        )

    @staticmethod
    async def validate_request[OutputT](  # noqa: PLR0913
        request: HttpRequest,
        schema: TypeForm[OutputT],
        *,
        strict: bool | None = None,
        from_attributes: bool | None = None,
        context: Mapping[str, object] | None = None,
        rules: Sequence[ValidationRule] = (),
        messages: Mapping[str, str] | None = None,
        attribute_labels: Mapping[str, str] | None = None,
        stop_on_first_error: bool = False,
    ) -> OutputT:
        """Validate merged input from a native request contract.

        Args:
            request: Incoming request whose body remains HTTP-owned.
            schema: Python or Pydantic-supported schema declaration.
            strict: Optional per-call coercion policy.
            from_attributes: Optional object-attribute extraction policy.
            context: Context passed to schema validators.
            rules: Ordered synchronous application rules.
            messages: Error-code or field-path message overrides.
            attribute_labels: Display names keyed by dotted field path.
            stop_on_first_error: Stop custom checks at the first failure.

        Returns:
            Typed schema output.
        """
        return await Validation.resolve_service().validate_request(
            request,
            schema,
            strict=strict,
            from_attributes=from_attributes,
            context=context,
            rules=rules,
            messages=messages,
            attribute_labels=attribute_labels,
            stop_on_first_error=stop_on_first_error,
        )

    @staticmethod
    async def validate_request_async[OutputT](  # noqa: PLR0913
        request: HttpRequest,
        schema: TypeForm[OutputT],
        *,
        strict: bool | None = None,
        from_attributes: bool | None = None,
        context: Mapping[str, object] | None = None,
        rules: Sequence[ValidationRule] = (),
        async_rules: Sequence[AsyncValidationRule] = (),
        messages: Mapping[str, str] | None = None,
        attribute_labels: Mapping[str, str] | None = None,
        stop_on_first_error: bool = False,
    ) -> OutputT:
        """Validate request input with asynchronous application rules.

        Args:
            request: Incoming request whose body remains HTTP-owned.
            schema: Python or Pydantic-supported schema declaration.
            strict: Optional per-call coercion policy.
            from_attributes: Optional object-attribute extraction policy.
            context: Context passed to schema validators.
            rules: Ordered synchronous application rules.
            async_rules: Ordered asynchronous application rules.
            messages: Error-code or field-path message overrides.
            attribute_labels: Display names keyed by dotted field path.
            stop_on_first_error: Stop custom checks at the first failure.

        Returns:
            Typed schema output.
        """
        return await Validation.resolve_service().validate_request_async(
            request,
            schema,
            strict=strict,
            from_attributes=from_attributes,
            context=context,
            rules=rules,
            async_rules=async_rules,
            messages=messages,
            attribute_labels=attribute_labels,
            stop_on_first_error=stop_on_first_error,
        )


__all__ = ["Validation"]
