"""Expose support contracts.

This declaration defines a documented Titanspan boundary.
"""

from titanspan.contracts.support.html_renderable import HtmlRenderable
from titanspan.contracts.support.repository import Repository

__all__ = ["HtmlRenderable", "Repository"]
