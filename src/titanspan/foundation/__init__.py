"""Expose the minimal application lifecycle API.

The package keeps imports focused on application composition.
"""

from titanspan.foundation.application import Application
from titanspan.foundation.exception_handler import ExceptionHandler
from titanspan.foundation.exceptions import ApplicationLifecycleError

__all__ = [
    "Application",
    "ApplicationLifecycleError",
    "ExceptionHandler",
]
