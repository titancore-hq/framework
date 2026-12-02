"""Delegate file downloads to Starlette.

The host handles range requests and file transfer.
"""

from collections.abc import Mapping
from pathlib import Path

from starlette.responses import FileResponse as BaseFileResponse


class FileResponse(BaseFileResponse):
    """Send an application-selected local file as a download.

    Applications must select trusted paths.
    """

    def __init__(
        self,
        path: str | Path,
        filename: str | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        """Configure the delegated file response.

        Args:
            path: Trusted local file path.
            filename: Suggested download name.
            headers: Additional response headers.
        """
        super().__init__(path, filename=filename, headers=headers)


__all__ = ["FileResponse"]
