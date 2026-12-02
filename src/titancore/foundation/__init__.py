"""Expose the minimal application lifecycle API.

The package keeps imports focused on application composition.
"""

from titancore.foundation.application import Application
from titancore.foundation.exception_handler import ExceptionHandler
from titancore.foundation.exceptions import ApplicationLifecycleError

__all__ = [
    "Application",
    "ApplicationLifecycleError",
    "ExceptionHandler",
]
