"""Adapt Starlette uploads to framework file and storage operations.

The parent request owns upload cleanup.
"""

from pathlib import PurePosixPath

from starlette.datastructures import UploadFile as BaseUploadedFile

from titancore.contracts.http.types import FilesystemResolver
from titancore.contracts.http.uploaded_file import (
    UploadedFile as UploadedFileContract,
)


class UploadedFile(UploadedFileContract):
    """Expose a parsed upload without recreating multipart handling.

    Client filenames and media types remain untrusted metadata.
    """

    def __init__(
        self,
        upload: BaseUploadedFile,
        filesystem: FilesystemResolver | None = None,
    ) -> None:
        """Retain the parsed upload.

        Args:
            upload: File supplied by Starlette's multipart parser.
            filesystem: Optional application filesystem resolver.
        """
        self._upload = upload
        self._filesystem = filesystem

    def get_client_original_name(self) -> str | None:
        """Read the filename supplied by the client.

        Treat this value as untrusted input.
        """
        return self._upload.filename

    def get_client_mime_type(self) -> str | None:
        """Read the media type supplied by the client.

        This value does not verify the file's contents.
        """
        return self._upload.content_type

    def get_size(self) -> int | None:
        """Read the size recorded by the multipart parser.

        An unmeasured upload may have no size.
        """
        return self._upload.size

    async def read(self, size: int = -1) -> bytes:
        """Read bytes from the current upload position.

        Args:
            size: Maximum bytes or minus one for the remaining contents.

        Returns:
            Bytes read from the upload.
        """
        return await self._upload.read(size)

    async def seek(self, offset: int) -> None:
        """Move the upload's read position.

        Args:
            offset: Absolute byte offset.
        """
        await self._upload.seek(offset)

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
        path = str(PurePosixPath(directory) / name)
        if self._filesystem is None:
            message = "Upload storage is not configured."
            raise RuntimeError(message)
        target = (await self._filesystem()).disk(disk)
        await self.seek(0)
        await target.put(path, await self.read())
        return path

    async def close(self) -> None:
        """Close the parsed upload.

        The parent request also closes remaining parsed files.
        """
        await self._upload.close()


__all__ = ["UploadedFile"]
