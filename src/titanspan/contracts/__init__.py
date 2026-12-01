"""Expose domain contracts over native dependency boundaries.

This declaration defines a documented Titanspan boundary.
"""

from titanspan.contracts.bootstrapper import Bootstrapper
from titanspan.contracts.container import Container
from titanspan.contracts.foundation import Application, ApplicationHost
from titanspan.contracts.support import HtmlRenderable, Repository

__all__ = [
    "Application",
    "ApplicationHost",
    "Bootstrapper",
    "Container",
    "HtmlRenderable",
    "Repository",
]
