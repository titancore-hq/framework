"""Expose foundation contracts.

Compose application services and framework lifecycle hooks.
"""

from titancore.contracts.foundation.application import Application
from titancore.contracts.foundation.exception_handler import ExceptionHandler

__all__ = ["Application", "ExceptionHandler"]
