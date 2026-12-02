"""Define the FilesystemManager application contract.

Implementations own their delegated dependency boundary.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from titancore.contracts.filesystem.filesystem import Filesystem as Disk


class FilesystemManager(Protocol):
    """Describe public FilesystemManager operations.

    Services resolve through application-owned contracts.
    """

    def disk(self, name: str | None = None) -> Disk:
        """Resolve one configured disk.

        Args:
            name: Disk name or the configured default.

        Returns:
            Cached application disk.
        """
        ...

    async def close(self) -> None:
        """Close disks resolved during the application lifecycle.

        Unused configurations never create backend resources.
        """
        ...


__all__ = ["FilesystemManager"]
