"""Expose validation contracts for application composition.

Concrete outcomes delegate to Pydantic models.
"""

from titanspan.contracts.validation.factory import Factory
from titanspan.contracts.validation.validator import Validator

__all__ = ["Factory", "Validator"]
