"""Expose foundation contracts.

This declaration defines a documented Titanspan boundary.
"""

from titanspan.contracts.foundation.application import Application
from titanspan.contracts.foundation.http import ApplicationHost

__all__ = ["Application", "ApplicationHost"]
