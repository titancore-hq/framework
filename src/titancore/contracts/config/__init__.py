"""Expose configuration contracts.

Expose the configuration contract through its module namespace.
"""

from titancore.contracts.config.repository import ConfigRepository

__all__ = ["ConfigRepository"]
