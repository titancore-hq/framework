"""Provide scoped access to a configured local fsspec disk.

The application controls the filesystem and its directory permissions.
"""

from pathlib import Path, PureWindowsPath
from typing import cast

from anyio import to_thread

# fsspec does not publish stubs for its local filesystem.
from fsspec.implementations.local import (  # type: ignore[import-untyped]
    LocalFileSystem,
)


class LocalDisk:
    """Read and write bytes within one application-controlled directory.

    Blocking operations run in AnyIO's native worker pool.
    """

    def __init__(self, root: Path) -> None:
        """Record the trusted disk root without opening a connection.

        The native disk creates parent directories on write.
        """
        self._root = root.resolve()
        self.native = LocalFileSystem(auto_mkdir=True)

    def _path(self, relative: str) -> str:
        """Resolve an untrusted relative path within the configured disk.

        Absolute paths, parent traversal, and symlink escapes fail closed.
        """
        path = Path(relative)
        windows = PureWindowsPath(relative)
        if (
            not relative
            or path.is_absolute()
            or windows.anchor
            or ".." in windows.parts
        ):
            message = "Storage paths must be relative to the disk."
            raise ValueError(message)
        resolved = (self._root / path).resolve()
        if resolved == self._root or not resolved.is_relative_to(self._root):
            message = "Storage paths must stay inside the disk."
            raise ValueError(message)
        return str(resolved)

    def _write(self, path: str, content: bytes) -> None:
        """Write bytes through the native filesystem.

        Resolve paths inside the worker before opening the file.
        """
        self.native.pipe_file(  # pyright: ignore[reportUnknownMemberType]
            self._path(path),
            content,
        )

    def _read(self, path: str) -> bytes:
        """Read bytes through the native filesystem.

        Missing files raise the native filesystem error.
        """
        data = self.native.cat_file(  # pyright: ignore[reportUnknownMemberType]
            self._path(path),
        )
        return cast("bytes", data)

    def _exists(self, path: str) -> bool:
        """Check whether a path exists within the disk.

        Native resolution still validates the path.
        """
        return self.native.exists(  # pyright: ignore[reportUnknownMemberType]
            self._path(path),
        )

    def _delete(self, path: str) -> None:
        """Remove a single file.

        Directory recursion is outside this API.
        """
        self.native.rm_file(  # pyright: ignore[reportUnknownMemberType]
            self._path(path),
        )

    async def put(self, path: str, content: bytes) -> None:
        """Write a document to the local disk.

        The operation runs off the event loop.
        """
        await to_thread.run_sync(self._write, path, content)

    async def get(self, path: str) -> bytes:
        """Read a document from the local disk.

        Return its native bytes.
        """
        return await to_thread.run_sync(self._read, path)

    async def exists(self, path: str) -> bool:
        """Check whether a document exists.

        Path validation still applies to missing files.
        """
        return await to_thread.run_sync(self._exists, path)

    async def delete(self, path: str) -> None:
        """Remove one local document.

        Use the native filesystem for advanced operations.
        """
        await to_thread.run_sync(self._delete, path)
