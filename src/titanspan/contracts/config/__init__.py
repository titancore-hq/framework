"""Expose configuration contracts.

Expose the configuration contract through its module namespace.
"""

from titanspan.contracts.config.repository import ConfigRepository

__all__ = ["ConfigRepository"]
