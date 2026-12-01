"""Build framework responses using Starlette implementations.

FastAPI retains JSON value conversion and ASGI response handling.
"""

from collections.abc import AsyncIterable, Iterable, Mapping
from pathlib import Path
from typing import Self

from fastapi.encoders import jsonable_encoder
from starlette.responses import JSONResponse as BaseJSONResponse
from starlette.responses import RedirectResponse as BaseRedirectResponse
from starlette.responses import Response as BaseResponse

from titanspan.http.file_response import FileResponse
from titanspan.http.streaming_response import StreamingResponse


class Response(BaseResponse):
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

    @classmethod
    def json(
        cls,
        data: object,
        status: int = 200,
        headers: Mapping[str, str] | None = None,
    ) -> Self:
        """Convert supported values and render JSON through the host.

        Args:
            data: JSON-compatible data or a host-supported model.
            status: HTTP status code.
            headers: Additional response headers.

        Returns:
            JSON response.
        """
        native = BaseJSONResponse(
            jsonable_encoder(data), status_code=status, headers=headers
        )
        return cls(bytes(native.body), status, native.headers)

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

    def header(self, name: str, value: str) -> Self:
        """Set a response header.

        Args:
            name: Header name.
            value: Header value.

        Returns:
            This response.
        """
        self.headers[name] = value
        return self

    def with_headers(self, headers: Mapping[str, str]) -> Self:
        """Set several response headers.

        Args:
            headers: Headers to merge into the response.

        Returns:
            This response.
        """
        self.headers.update(headers)
        return self


__all__ = ["Response"]
