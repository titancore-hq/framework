"""Expose the minimal application lifecycle API.

The package keeps imports focused on application composition.
"""

from titanspan.config.application import ApplicationSettings
from titanspan.foundation.application import Application
from titanspan.foundation.bootstrap import bootstrap
from titanspan.foundation.exceptions import ApplicationLifecycleError
from titanspan.foundation.service_provider import ServiceProvider

__all__ = [
    "Application",
    "ApplicationLifecycleError",
    "ApplicationSettings",
    "ServiceProvider",
    "bootstrap",
]
