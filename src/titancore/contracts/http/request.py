"""Describe the framework HTTP request boundary.

The host owns transport and parsing mechanics.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from pydantic import BaseModel

    from titancore.contracts.auth import Authenticatable
    from titancore.contracts.http.uploaded_file import UploadedFile


class Request(Protocol):
    """Expose supported request operations.

    Concrete adapters delegate to the host library.
    """

    def method(self) -> str:
        """Read the HTTP method.

        The host supplies the normalized uppercase method.
        """
        ...

    def is_method(self, method: str) -> bool:
        """Compare the HTTP method without case sensitivity.

        Args:
            method: Method name to compare.

        Returns:
            Whether the current method matches.
        """
        ...

    def path(self) -> str:
        """Read the URL path.

        Query parameters are available through query input.
        """
        ...

    def url(self) -> str:
        """Read the absolute URL without its query string.

        The host supplies scheme and authority.
        """
        ...

    def full_url(self) -> str:
        """Read the absolute URL including its query string.

        URL decoding remains the host's responsibility.
        """
        ...

    def header(self, name: str, default: str | None = None) -> str | None:
        """Read a header without case sensitivity.

        Args:
            name: Header name.
            default: Fallback for an absent header.

        Returns:
            Header value or the fallback.
        """
        ...

    def bearer_token(self) -> str | None:
        """Extract a single bearer credential.

        Missing or malformed authorization headers return None.
        """
        ...

    def ip(self) -> str | None:
        """Read the peer address supplied by the host.

        Proxy header trust remains host configuration.
        """
        ...

    def query(self, key: str | None = None, default: object = None) -> object:
        """Read query parameters using nested input conventions.

        Args:
            key: Key path or None for the complete mapping.
            default: Fallback for an absent key.

        Returns:
            Query input or the fallback.
        """
        ...

    async def json(
        self, key: str | None = None, default: object = None
    ) -> object:
        """Read JSON input through Starlette's cached parser.

        Args:
            key: Nested path or None for the complete JSON value.
            default: Fallback for an absent path.

        Returns:
            JSON value or the fallback.

        Raises:
            RequestParsingError: If the body is malformed JSON.
        """
        ...

    async def all(self) -> dict[str, object]:
        """Combine query input with structured body fields.

        Body values take precedence over query values with the same key.
        """
        ...

    async def input(
        self, key: str | None = None, default: object = None
    ) -> object:
        """Read combined input using dot notation.

        Args:
            key: Nested path or None for all fields.
            default: Fallback for an absent field.

        Returns:
            Input value or the fallback.
        """
        ...

    async def validate(
        self, schema: type[BaseModel], *, strict: bool | None = None
    ) -> dict[str, object]:
        """Validate combined input through an application schema.

        Args:
            schema: Pydantic object model declaring input constraints.
            strict: Optional override of model coercion behavior.

        Returns:
            Validated fields and schema defaults.
        """
        ...

    async def has(self, key: str) -> bool:
        """Determine whether a field exists, including a null value.

        Args:
            key: Field path.

        Returns:
            Whether the field exists.
        """
        ...

    async def only(self, keys: list[str]) -> dict[str, object]:
        """Select fields using the shared array helper.

        Args:
            keys: Field paths to select.

        Returns:
            Selected input fields.
        """
        ...

    async def except_(self, keys: list[str]) -> dict[str, object]:
        """Remove fields using the shared array helper.

        Args:
            keys: Field paths to omit.

        Returns:
            Remaining input fields.
        """
        ...

    async def file(self, key: str) -> UploadedFile | None:
        """Read one parsed multipart upload.

        Args:
            key: Multipart field name.

        Returns:
            Upload adapter or None for a missing or non-file field.
        """
        ...

    async def body(self) -> bytes:
        """Read the complete raw body.

        Starlette caches the bytes for subsequent consumers.
        """
        ...

    def user(self) -> Authenticatable | None:
        """Read the account selected by authentication middleware.

        Unauthenticated requests have no selected account.
        """
        ...

    async def close(self) -> None:
        """Close parsed multipart resources after response completion.

        The request scope owns automatic cleanup.
        """
        ...


__all__ = ["Request"]
