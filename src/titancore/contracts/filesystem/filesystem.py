"""Define the Filesystem application contract.

Implementations own their delegated dependency boundary.
"""

from __future__ import annotations

from typing import Protocol


class Filesystem(Protocol):
    """Describe public Filesystem operations.

    Services resolve through application-owned contracts.
    """

    def path(self, path: str) -> str:
        """Resolve a relative path within the disk.

        Args:
            path: Relative object or file name.

        Returns:
            Backend path confined to the configured root.
        """
        ...

    async def put(self, path: str, contents: bytes | str) -> bool:
        """Write bytes or UTF-8 text.

        Args:
            path: Relative file name.
            contents: Contents to store.

        Returns:
            Whether the write completed.
        """
        ...

    async def get(self, path: str) -> bytes:
        """Read the complete file as bytes.

        Args:
            path: Relative file name.

        Returns:
            Stored bytes.
        """
        ...

    async def exists(self, path: str) -> bool:
        """Determine whether a path exists.

        Args:
            path: Relative file name.

        Returns:
            Whether the backend contains the path.
        """
        ...

    async def delete(self, path: str) -> bool:
        """Delete an existing file.

        Args:
            path: Relative file name.

        Returns:
            Whether a file was removed.
        """
        ...

    async def missing(self, path: str) -> bool:
        """Determine whether a file is absent.

        Args:
            path: Relative file name.

        Returns:
            Whether the file is missing.
        """
        ...

    async def size(self, path: str) -> int:
        """Read the number of bytes stored.

        Args:
            path: Relative file name.

        Returns:
            File size in bytes.
        """
        ...

    async def copy(self, source: str, destination: str) -> bool:
        """Copy one file within the disk.

        Args:
            source: Existing relative file name.
            destination: Destination relative file name.

        Returns:
            Whether the copy completed.
        """
        ...

    async def move(self, source: str, destination: str) -> bool:
        """Copy a file and remove the source after success.

        Args:
            source: Existing relative file name.
            destination: Destination relative file name.

        Returns:
            Whether the move completed.
        """
        ...

    async def all_files(self, directory: str = ".") -> list[str]:
        """List files recursively beneath a directory.

        Args:
            directory: Relative directory or object prefix.

        Returns:
            Sorted file names relative to the disk root.
        """
        ...

    async def temporary_url(self, path: str, expires: int = 3600) -> str:
        """Sign an S3-compatible download URL.

        Args:
            path: Relative object name.
            expires: URL lifetime in seconds.

        Returns:
            Presigned object URL.
        """
        ...

    async def close(self) -> None:
        """Release connections owned by this disk.

        Cleanup is idempotent and does not create an unused S3 session.
        """
        ...


__all__ = ["Filesystem"]
