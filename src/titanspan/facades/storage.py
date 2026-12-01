"""Expose the application-owned filesystem facade.

Facade calls resolve services from the current application scope.
"""

from titanspan.contracts.filesystem import Filesystem, FilesystemManager
from titanspan.facades.app import App


class Storage:
    """Forward operations to the active filesystem service.

    The application container owns service lifetime and configuration.
    """

    @classmethod
    async def manager(cls) -> FilesystemManager:
        """Resolve the active application manager.

        Returns:
            Application-owned manager.
        """
        app = App.scoped_application() or App.current_application()
        if app is None:
            message = "Storage service is not configured."
            raise RuntimeError(message)
        return await app.get(FilesystemManager)

    @classmethod
    async def disk(cls, name: str | None = None) -> Filesystem:
        """Resolve a named filesystem disk.

        Args:
            name: Disk name or the configured default.

        Returns:
            Application-owned disk.
        """
        return (await cls.manager()).disk(name)

    @classmethod
    async def put(cls, path: str, contents: bytes | str) -> bool:
        """Write bytes or UTF-8 text.

        Args:
            path: Relative file name.
            contents: Contents to store.

        Returns:
            Whether the write completed.
        """
        return await (await cls.disk()).put(path, contents)

    @classmethod
    async def get(cls, path: str) -> bytes:
        """Read the complete file as bytes.

        Args:
            path: Relative file name.

        Returns:
            Stored bytes.
        """
        return await (await cls.disk()).get(path)

    @classmethod
    async def exists(cls, path: str) -> bool:
        """Determine whether a path exists.

        Args:
            path: Relative file name.

        Returns:
            Whether the backend contains the path.
        """
        return await (await cls.disk()).exists(path)

    @classmethod
    async def delete(cls, path: str) -> bool:
        """Delete an existing file.

        Args:
            path: Relative file name.

        Returns:
            Whether a file was removed.
        """
        return await (await cls.disk()).delete(path)

    @classmethod
    async def missing(cls, path: str) -> bool:
        """Determine whether a file is absent.

        Args:
            path: Relative file name.

        Returns:
            Whether the file is missing.
        """
        return await (await cls.disk()).missing(path)

    @classmethod
    async def size(cls, path: str) -> int:
        """Read the number of bytes stored.

        Args:
            path: Relative file name.

        Returns:
            File size in bytes.
        """
        return await (await cls.disk()).size(path)

    @classmethod
    async def copy(cls, source: str, destination: str) -> bool:
        """Copy one file within the disk.

        Args:
            source: Existing relative file name.
            destination: Destination relative file name.

        Returns:
            Whether the copy completed.
        """
        return await (await cls.disk()).copy(source, destination)

    @classmethod
    async def move(cls, source: str, destination: str) -> bool:
        """Copy a file and remove the source after success.

        Args:
            source: Existing relative file name.
            destination: Destination relative file name.

        Returns:
            Whether the move completed.
        """
        return await (await cls.disk()).move(source, destination)

    @classmethod
    async def all_files(cls, directory: str = ".") -> list[str]:
        """List files recursively beneath a directory.

        Args:
            directory: Relative directory or object prefix.

        Returns:
            Sorted file names relative to the disk root.
        """
        return await (await cls.disk()).all_files(directory)

    @classmethod
    async def temporary_url(cls, path: str, expires: int = 3600) -> str:
        """Sign an S3-compatible download URL.

        Args:
            path: Relative object name.
            expires: URL lifetime in seconds.

        Returns:
            Presigned object URL.
        """
        return await (await cls.disk()).temporary_url(path, expires)


__all__ = ["Storage"]
