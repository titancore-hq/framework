"""Describe S3-only capabilities at the delegated storage boundary.

Local filesystems use the shared backend contract without these operations.
"""

from asyncio import AbstractEventLoop
from typing import Protocol

from titanspan.contracts.filesystem.backend import FilesystemBackend


class S3Backend(FilesystemBackend, Protocol):
    """Describe native S3 session cleanup and URL signing.

    The disk selects this boundary only for its S3 driver.
    """

    loop: AbstractEventLoop
    s3: object

    def url(self, path: str, expires: int = 3600) -> str:
        """Sign a temporary object download URL.

        Args:
            path: Object path including its bucket.
            expires: Lifetime in seconds.

        Returns:
            Signed download URL.
        """
        ...

    def close_session(self, loop: AbstractEventLoop, s3: object) -> None:
        """Close the native connection pool.

        Args:
            loop: Native I/O event loop.
            s3: Native object client.
        """
        ...


__all__ = ["S3Backend"]
