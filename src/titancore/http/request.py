"""Expose framework input access over Starlette's request parser.

Nested input lookup uses small local helpers over plain mappings
and sequences.
"""

from collections.abc import Mapping
from json import JSONDecodeError
from typing import TYPE_CHECKING, cast

from starlette.datastructures import UploadFile as BaseUploadedFile
from starlette.requests import Request as BaseRequest

from titancore.contracts.auth import Authenticatable
from titancore.contracts.http.request import Request as RequestContract
from titancore.contracts.http.types import FilesystemResolver
from titancore.http.exceptions import RequestParsingError
from titancore.http.uploaded_file import UploadedFile
from titancore.support.paths import nested_forget, nested_get, nested_has
from titancore.validation.factory import Factory as ValidationFactory

if TYPE_CHECKING:
    from pydantic import BaseModel


class Request(RequestContract):
    """Read HTTP metadata, structured input, and uploaded files.

    The HTTP service provider owns this adapter for one request.
    """

    def __init__(
        self,
        request: BaseRequest,
        filesystem: FilesystemResolver | None = None,
    ) -> None:
        """Retain the native request and its parser caches.

        Args:
            request: Request selected by the HTTP integration.
            filesystem: Lazy application filesystem resolver.
        """
        self._request = request
        self._filesystem = filesystem

    def method(self) -> str:
        """Read the HTTP method.

        The host supplies the normalized uppercase method.
        """
        return self._request.method

    def is_method(self, method: str) -> bool:
        """Compare the HTTP method without case sensitivity.

        Args:
            method: Method name to compare.

        Returns:
            Whether the current method matches.
        """
        return self.method() == method.upper()

    def path(self) -> str:
        """Read the URL path.

        Query parameters are available through query input.
        """
        return self._request.url.path.strip("/") or "/"

    def url(self) -> str:
        """Read the absolute URL without its query string.

        The host supplies scheme and authority.
        """
        return str(self._request.url.replace(query=""))

    def full_url(self) -> str:
        """Read the absolute URL including its query string.

        URL decoding remains the host's responsibility.
        """
        return str(self._request.url)

    def header(self, name: str, default: str | None = None) -> str | None:
        """Read a header without case sensitivity.

        Args:
            name: Header name.
            default: Fallback for an absent header.

        Returns:
            Header value or the fallback.
        """
        return self._request.headers.get(name, default)

    def bearer_token(self) -> str | None:
        """Extract a single bearer credential.

        Missing or malformed authorization headers return None.
        """
        scheme, _, token = (self.header("authorization") or "").partition(" ")
        if (
            scheme.lower() != "bearer"
            or not token
            or any(c.isspace() for c in token)
        ):
            return None
        return token

    def ip(self) -> str | None:
        """Read the peer address supplied by the host.

        Proxy header trust remains host configuration.
        """
        client = self._request.client
        return None if client is None else client.host

    def query(self, key: str | None = None, default: object = None) -> object:
        """Read query parameters using nested input conventions.

        Args:
            key: Key path or None for the complete mapping.
            default: Fallback for an absent key.

        Returns:
            Query input or the fallback.
        """
        values = dict(self._request.query_params)
        return values if key is None else nested_get(values, key, default)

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
        try:
            value: object = await self._request.json()
        except (JSONDecodeError, UnicodeDecodeError) as error:
            raise RequestParsingError from error
        return value if key is None else nested_get(value, key, default)

    async def all(self) -> dict[str, object]:
        """Combine query input with structured body fields.

        Body values take precedence over query values with the same key.
        """
        values: dict[str, object] = dict(self._request.query_params)
        content_type = (
            (self.header("content-type") or "").split(";")[0].strip().lower()
        )
        if content_type == "application/json" or content_type.endswith("+json"):
            body = await self.json()
            if not isinstance(body, Mapping):
                raise RequestParsingError
            values.update(cast("Mapping[str, object]", body))
        elif content_type in {
            "application/x-www-form-urlencoded",
            "multipart/form-data",
        }:
            form = await self._request.form()
            for key, value in form.items():
                values[key] = (
                    UploadedFile(value, self._filesystem)
                    if isinstance(value, BaseUploadedFile)
                    else value
                )
        return values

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
        values = await self.all()
        return values if key is None else nested_get(values, key, default)

    async def validate(
        self, schema: "type[BaseModel]", *, strict: bool | None = None
    ) -> dict[str, object]:
        """Validate combined input through an application schema.

        Args:
            schema: Pydantic object model declaring input constraints.
            strict: Optional override of model coercion behavior.

        Returns:
            Validated fields and schema defaults.
        """
        return ValidationFactory().validate(
            await self.all(), schema, strict=strict
        )

    async def has(self, key: str) -> bool:
        """Determine whether a field exists, including a null value.

        Args:
            key: Field path.

        Returns:
            Whether the field exists.
        """
        return nested_has(await self.all(), key)

    async def only(self, keys: list[str]) -> dict[str, object]:
        """Select only the requested top-level fields.

        Args:
            keys: Field paths to select.

        Returns:
            Selected input fields.
        """
        values = await self.all()
        wanted = set(keys)
        return {key: value for key, value in values.items() if key in wanted}

    async def except_(self, keys: list[str]) -> dict[str, object]:
        """Remove the requested direct or nested fields.

        Args:
            keys: Field paths to omit.

        Returns:
            Remaining input fields.
        """
        values = dict(await self.all())
        for key in keys:
            nested_forget(values, key)
        return values

    async def file(self, key: str) -> UploadedFile | None:
        """Read one parsed multipart upload.

        Args:
            key: Multipart field name.

        Returns:
            Upload adapter or None for a missing or non-file field.
        """
        value = (await self._request.form()).get(key)
        return (
            UploadedFile(value, self._filesystem)
            if isinstance(value, BaseUploadedFile)
            else None
        )

    async def body(self) -> bytes:
        """Read the complete raw body.

        Starlette caches the bytes for subsequent consumers.
        """
        return await self._request.body()

    def user(self) -> Authenticatable | None:
        """Read the account selected by authentication middleware.

        Unauthenticated requests have no selected account.
        """
        return cast(
            "Authenticatable | None", getattr(self._request.state, "user", None)
        )

    async def close(self) -> None:
        """Close parsed multipart resources after response completion.

        The request scope owns automatic cleanup.
        """
        await self._request.close()


__all__ = ["Request"]
