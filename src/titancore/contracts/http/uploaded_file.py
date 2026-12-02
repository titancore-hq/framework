"""Describe the framework HTTP uploaded file boundary.

The host owns transport and parsing mechanics.
"""

from __future__ import annotations

from typing import Protocol


class UploadedFile(Protocol):
    """Expose supported uploaded file operations.

    Concrete adapters delegate to the host library.
    """

    def get_client_original_name(self) -> str | None:
        """Read the filename supplied by the client.

        Treat this value as untrusted input.
        """
        ...

    def get_client_mime_type(self) -> str | None:
        """Read the media type supplied by the client.

        This value does not verify the file's contents.
        """
        ...

    def get_size(self) -> int | None:
        """Read the size recorded by the multipart parser.

        An unmeasured upload may have no size.
        """
        ...

    async def read(self, size: int = -1) -> bytes:
        """Read bytes from the current upload position.

        Args:
            size: Maximum bytes or minus one for the remaining contents.

        Returns:
            Bytes read from the upload.
        """
        ...

    async def seek(self, offset: int) -> None:
        """Move the upload's read position.

        Args:
            offset: Absolute byte offset.
        """
        ...

    async def store_as(
        self, directory: str, name: str, disk: str | None = None
    ) -> str:
        """Write the complete upload through the storage module.

        Args:
            directory: Relative destination directory.
            name: Application-selected destination filename.
            disk: Named disk or the configured default.

        Returns:
            Relative stored file name.
        """
        ...

    async def close(self) -> None:
        """Close the parsed upload.

        The parent request also closes remaining parsed files.
        """
        ...


__all__ = ["UploadedFile"]
