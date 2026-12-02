"""Build framework responses using Starlette implementations.

FastAPI retains JSON value conversion and ASGI response handling.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from starlette.responses import RedirectResponse as BaseRedirectResponse
from starlette.responses import Response as BaseResponse

from titancore.http.file_response import FileResponse
from titancore.http.json_response import JsonResponse
from titancore.http.response_headers import ResponseHeaders
from titancore.http.streaming_response import StreamingResponse

if TYPE_CHECKING:
    from collections.abc import AsyncIterable, Iterable, Mapping
    from pathlib import Path


class Response(ResponseHeaders, BaseResponse):
    """Expose small response factories and fluent header updates.

    Instances remain native ASGI-compatible responses.
    """

    def __init__(
        self,
        content: str | bytes = "",
        status: int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = "text/plain",
    ) -> None:
        """Create a text or byte response.

        Args:
            content: Response contents.
            status: HTTP status code.
            headers: Additional response headers.
            media_type: Response content type.
        """
        super().__init__(
            content, status_code=status, headers=headers, media_type=media_type
        )

    @staticmethod
    def json(
        data: object,
        status: int = 200,
        headers: Mapping[str, str] | None = None,
    ) -> JsonResponse:
        """Convert supported values and render JSON through the host.

        Args:
            data: JSON-compatible data or a host-supported model.
            status: HTTP status code.
            headers: Additional response headers.

        Returns:
            JSON response.
        """
        return JsonResponse(data, status, headers)

    @classmethod
    def no_content(
        cls, status: int = 204, headers: Mapping[str, str] | None = None
    ) -> Self:
        """Create an empty response.

        Args:
            status: HTTP status code.
            headers: Additional response headers.

        Returns:
            Empty response.
        """
        return cls(b"", status, headers, media_type=None)

    @classmethod
    def redirect(
        cls,
        url: str,
        status: int = 302,
        headers: Mapping[str, str] | None = None,
    ) -> Self:
        """Create a URL-encoded redirect through Starlette.

        Args:
            url: Application-selected destination URL.
            status: Redirect status code.
            headers: Additional response headers.

        Returns:
            Redirect response.
        """
        native = BaseRedirectResponse(url, status_code=status, headers=headers)
        return cls(bytes(native.body), status, native.headers, media_type=None)

    @staticmethod
    def download(
        path: str | Path,
        filename: str | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> FileResponse:
        """Send an application-selected file.

        Args:
            path: Trusted local file path.
            filename: Suggested download filename.
            headers: Additional response headers.

        Returns:
            Delegated file response.
        """
        return FileResponse(path, filename, headers)

    @staticmethod
    def stream(
        content: AsyncIterable[str | bytes] | Iterable[str | bytes],
        status: int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
    ) -> StreamingResponse:
        """Stream chunks through the host.

        Args:
            content: Iterator yielding response chunks.
            status: HTTP status code.
            headers: Additional response headers.
            media_type: Response content type.

        Returns:
            Delegated streaming response.
        """
        return StreamingResponse(content, status, headers, media_type)


__all__ = ["Response"]
