"""Expose validation contracts for application composition.

Concrete outcomes delegate to Pydantic models.
"""

from titancore.contracts.validation.factory import Factory
from titancore.contracts.validation.validator import Validator

__all__ = ["Factory", "Validator"]
