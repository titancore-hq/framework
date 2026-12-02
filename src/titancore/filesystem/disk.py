"""Provide scoped file operations over local and S3-compatible storage.

Blocking dependency operations run outside the application event loop.
"""

from asyncio import to_thread
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, cast

import fsspec  # type: ignore[reportMissingTypeStubs]

if TYPE_CHECKING:
    from titancore.contracts.filesystem.backend import FilesystemBackend
    from titancore.contracts.filesystem.s3_backend import S3Backend

from titancore.contracts.filesystem.filesystem import (
    Filesystem as FilesystemContract,
)


class Disk(FilesystemContract):
    """Scope storage operations to a configured root.

    S3-compatible endpoints include R2 and local object storage servers.
    """

    def __init__(
        self,
        root: str,
        *,
        driver: str = "local",
        options: dict[str, object] | None = None,
    ) -> None:
        """Create a disk with backend connection options.

        Args:
            root: Local directory or bucket and optional prefix.
            driver: Either local or s3.
            options: Backend connection settings.
        """
        if driver not in {"local", "s3"}:
            message = f"Unsupported filesystem driver: {driver}"
            raise ValueError(message)
        self._local = driver == "local"
        self._root = (
            str(Path(root).resolve()) if self._local else root.strip("/")
        )
        # fsspec factories are untyped. Keep narrowing at this join point.
        factory = cast(
            "Callable[..., FilesystemBackend]",
            fsspec.filesystem,  # type: ignore[reportUnknownMemberType]
        )
        self._filesystem = factory(
            "file" if self._local else "s3",
            skip_instance_cache=True,
            **(options or {}),
        )
        self._closed = False
        self._used = False

    def path(self, path: str) -> str:
        """Resolve a relative path within the disk.

        Args:
            path: Relative object or file name.

        Returns:
            Backend path confined to the configured root.
        """
        if self._closed:
            message = "Filesystem disk is closed."
            raise RuntimeError(message)
        relative = PurePosixPath(path)
        if (
            not path
            or "\x00" in path
            or "\\" in path
            or relative.is_absolute()
            or ".." in relative.parts
        ):
            message = "Disk paths must remain within their root."
            raise ValueError(message)
        target = (
            self._root if str(relative) == "." else f"{self._root}/{relative}"
        )
        if self._local:
            resolved = Path(target).resolve()
            if not resolved.is_relative_to(self._root):
                message = "Disk paths must remain within their root."
                raise ValueError(message)
            return str(resolved)
        return target

    async def put(self, path: str, contents: bytes | str) -> bool:
        """Write bytes or UTF-8 text.

        Args:
            path: Relative file name.
            contents: Contents to store.

        Returns:
            Whether the write completed.
        """
        target = self.path(path)
        if self._local:
            await to_thread(
                Path(target).parent.mkdir, parents=True, exist_ok=True
            )
        data = contents.encode() if isinstance(contents, str) else contents
        await self._run(self._filesystem.pipe_file, target, data)
        return True

    async def get(self, path: str) -> bytes:
        """Read the complete file as bytes.

        Args:
            path: Relative file name.

        Returns:
            Stored bytes.
        """
        return bytes(
            await self._run(self._filesystem.cat_file, self.path(path))
        )

    async def exists(self, path: str) -> bool:
        """Determine whether a path exists.

        Args:
            path: Relative file name.

        Returns:
            Whether the backend contains the path.
        """
        return bool(await self._run(self._filesystem.exists, self.path(path)))

    async def delete(self, path: str) -> bool:
        """Delete an existing file.

        Args:
            path: Relative file name.

        Returns:
            Whether a file was removed.
        """
        try:
            await self._run(self._filesystem.rm_file, self.path(path))
        except FileNotFoundError:
            return False
        return True

    async def missing(self, path: str) -> bool:
        """Determine whether a file is absent.

        Args:
            path: Relative file name.

        Returns:
            Whether the file is missing.
        """
        return not await self.exists(path)

    async def size(self, path: str) -> int:
        """Read the number of bytes stored.

        Args:
            path: Relative file name.

        Returns:
            File size in bytes.
        """
        return await self._run(self._filesystem.size, self.path(path))

    async def copy(self, source: str, destination: str) -> bool:
        """Copy one file within the disk.

        Args:
            source: Existing relative file name.
            destination: Destination relative file name.

        Returns:
            Whether the copy completed.
        """
        target = self.path(destination)
        if self._local:
            await to_thread(
                Path(target).parent.mkdir, parents=True, exist_ok=True
            )
        await self._run(self._filesystem.cp_file, self.path(source), target)
        return True

    async def move(self, source: str, destination: str) -> bool:
        """Copy a file and remove the source after success.

        Args:
            source: Existing relative file name.
            destination: Destination relative file name.

        Returns:
            Whether the move completed.
        """
        if self.path(source) == self.path(destination):
            return await self.exists(source)
        await self.copy(source, destination)
        return await self.delete(source)

    async def all_files(self, directory: str = ".") -> list[str]:
        """List files recursively beneath a directory.

        Args:
            directory: Relative directory or object prefix.

        Returns:
            Sorted file names relative to the disk root.
        """
        files = await self._run(self._filesystem.find, self.path(directory))
        prefix = self._root + "/"
        return sorted(path.removeprefix(prefix) for path in files)

    async def temporary_url(self, path: str, expires: int = 3600) -> str:
        """Sign an S3-compatible download URL.

        Args:
            path: Relative object name.
            expires: URL lifetime in seconds.

        Returns:
            Presigned object URL.
        """
        target = self.path(path)
        if self._local:
            message = "Temporary URLs require an S3-compatible disk."
            raise ValueError(message)
        backend = cast("S3Backend", self._filesystem)
        return await self._run(backend.url, target, expires=expires)

    async def close(self) -> None:
        """Release connections owned by this disk.

        Cleanup is idempotent and does not create an unused S3 session.
        """
        if self._closed:
            return
        self._closed = True
        if not self._local and self._used:
            backend = cast("S3Backend", self._filesystem)
            await to_thread(
                backend.close_session,
                backend.loop,
                backend.s3,
            )

    async def _run[**P, T](
        self,
        operation: Callable[P, T],
        *args: P.args,
        **kwargs: P.kwargs,
    ) -> T:
        """Run a backend operation in a worker thread.

        Args:
            operation: Backend callable.
            *args: Positional backend arguments.
            **kwargs: Keyword backend arguments.

        Returns:
            The backend result.
        """
        self._used = True
        return await to_thread(operation, *args, **kwargs)


__all__ = ["Disk"]
