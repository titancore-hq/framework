"""Expose the native Pydantic-backed application Validation component.

Pydantic owns schema validation; Titanspan adds service integration, rules,
and safe field-oriented errors.
"""

from titanspan.contracts.validation import (
    AsyncValidationRule,
    AsyncValidationRuleCheck,
    ValidationIssue,
    ValidationResult,
    ValidationRule,
    ValidationRuleCheck,
    ValidationService,
)
from titanspan.validation.configuration import ValidationConfiguration
from titanspan.validation.exceptions import (
    AsyncValidationRequiredError,
    ValidationConfigurationError,
    ValidationError,
    ValidationException,
)
from titanspan.validation.fastapi import install_validation_handlers
from titanspan.validation.response import ValidationErrorBody
from titanspan.validation.service_provider import ValidationServiceProvider
from titanspan.validation.validator import Validator

__all__ = [
    "AsyncValidationRequiredError",
    "AsyncValidationRule",
    "AsyncValidationRuleCheck",
    "ValidationConfiguration",
    "ValidationConfigurationError",
    "ValidationError",
    "ValidationErrorBody",
    "ValidationException",
    "ValidationIssue",
    "ValidationResult",
    "ValidationRule",
    "ValidationRuleCheck",
    "ValidationService",
    "ValidationServiceProvider",
    "Validator",
    "install_validation_handlers",
]
