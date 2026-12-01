"""Expose foundation contracts.

Compose application services and framework lifecycle hooks.
"""

from titanspan.contracts.foundation.application import Application
from titanspan.contracts.foundation.exception_handler import ExceptionHandler

__all__ = ["Application", "ExceptionHandler"]
