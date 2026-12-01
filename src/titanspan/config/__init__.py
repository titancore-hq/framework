"""Expose the application configuration repository.

The public package keeps repository imports short for application code.
"""

from titanspan.config.repository import Repository

__all__ = ["Repository"]
