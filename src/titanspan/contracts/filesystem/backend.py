"""Type the narrow delegated filesystem boundary.

Only the owning filesystem module uses these dependency operations.
"""

from asyncio import AbstractEventLoop
from typing import Protocol


class FilesystemBackend(Protocol):
    """Describe the fsspec operations used by disk adapters.

    Native implementations own connection pools and file transport.
    """

    loop: AbstractEventLoop
    s3: object

    def pipe_file(self, path: str, value: bytes) -> None:
        """Write a complete file.

        Implementations delegate this operation to their backend.
        """
        ...

    def cat_file(self, path: str) -> bytes:
        """Read a complete file.

        Implementations delegate this operation to their backend.
        """
        ...

    def exists(self, path: str) -> bool:
        """Test path existence.

        Implementations delegate this operation to their backend.
        """
        ...

    def rm_file(self, path: str) -> None:
        """Remove one file.

        Implementations delegate this operation to their backend.
        """
        ...

    def cp_file(self, source: str, destination: str) -> None:
        """Copy one file.

        Implementations delegate this operation to their backend.
        """
        ...

    def size(self, path: str) -> int:
        """Read file size.

        Implementations delegate this operation to their backend.
        """
        ...

    def find(self, path: str) -> list[str]:
        """List files recursively.

        Implementations delegate this operation to their backend.
        """
        ...

    def url(self, path: str, expires: int = 3600) -> str:
        """Sign a temporary object URL.

        Implementations delegate this operation to their backend.
        """
        ...

    def close_session(self, loop: AbstractEventLoop, s3: object) -> None:
        """Close the S3 connection pool.

        Implementations delegate this operation to their backend.
        """
        ...


__all__ = ["FilesystemBackend"]
