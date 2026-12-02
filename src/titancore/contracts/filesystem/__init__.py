"""Expose filesystem contracts.

Contracts retain framework-owned service names.
"""

from titancore.contracts.filesystem.filesystem import Filesystem
from titancore.contracts.filesystem.manager import FilesystemManager

__all__ = ["Filesystem", "FilesystemManager"]
