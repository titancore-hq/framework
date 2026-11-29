"""Expose the Pydantic Settings base used by applications.

Applications can define settings models without importing internals.
"""

from titanspan.config.settings import Settings

__all__ = ["Settings"]
