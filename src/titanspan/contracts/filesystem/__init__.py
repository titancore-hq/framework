"""Expose filesystem contracts.

Contracts retain framework-owned service names.
"""

from titanspan.contracts.filesystem.filesystem import Filesystem
from titanspan.contracts.filesystem.manager import FilesystemManager

__all__ = ["Filesystem", "FilesystemManager"]
