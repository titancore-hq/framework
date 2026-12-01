"""Expose domain contracts over native dependency boundaries.

This declaration defines a documented Titanspan boundary.
"""

from titanspan.contracts.foundation import Application
from titanspan.contracts.support import HtmlRenderable, Repository

__all__ = [
    "Application",
    "HtmlRenderable",
    "Repository",
]
