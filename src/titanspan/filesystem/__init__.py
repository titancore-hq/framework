"""Expose local filesystem access.

Fsspec owns native file operations.
"""

from titanspan.filesystem.local import LocalDisk

__all__ = ["LocalDisk"]
