"""Verify framework request and response adapters through real routes.

FastAPI and framework input parsing share one native request cache.
"""

from asyncio import run
from collections.abc import AsyncIterator
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient

from titanspan import Application
from titanspan.contracts.http import Request as RequestContract
from titanspan.filesystem import FilesystemServiceProvider
from titanspan.foundation.http import FromContainer, Kernel, inject
from titanspan.http import Request, Response, UploadedFile
from titanspan.routing import Router

if TYPE_CHECKING:
    from httpx2 import Client

pytestmark = [pytest.mark.integration, pytest.mark.architecture]
HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_NO_CONTENT = 204
HTTP_REDIRECT = 302


def test_framework_requests_share_native_body_parsing(tmp_path: Path) -> None:
    """Mix native body validation with injected framework input.

    Including router definitions preserves the actual request context.
    """
    app = Application(tmp_path)
    kernel = Kernel(app)
    router = cast("Router", app.make(Router))

    @inject
    async def inspect_input(
        payload: dict[str, object],
        request: FromContainer[Request],
        same: FromContainer[RequestContract],
    ) -> Response:
        """Read the body after the host parsed the endpoint payload.

        Args:
            payload: Host-validated body.
            request: Framework request adapter.
            same: Contract alias for the same request.

        Returns:
            JSON with values from both parsing entry points.
        """
        assert request is same
        assert await request.json() == payload
        return Response.json(
            {"name": await request.input("name"), "page": request.query("page")}
        ).header("X-Framework", "yes")

    router.post("/inspect", inspect_input)
    with TestClient(kernel.asgi) as native_client:
        response = cast("Client", native_client).post(
            "/inspect?page=2", json={"name": "body"}
        )
    assert response.status_code == HTTP_OK
    assert response.json() == {"name": "body", "page": "2"}
    assert response.headers["x-framework"] == "yes"


def test_direct_kernel_routes_and_bad_input(tmp_path: Path) -> None:
    """Support injected requests on direct kernel routes too.

    Malformed structured input produces a safe bad-request response.
    """
    kernel = Kernel(Application(tmp_path))

    @kernel.asgi.post("/input")
    @inject
    async def input_route(request: FromContainer[Request]) -> Response:
        """Read combined input through the framework.

        Args:
            request: Active framework request.

        Returns:
            JSON input.
        """
        return Response.json(await request.all())

    with TestClient(kernel.asgi) as native_client:
        client = cast("Client", native_client)
        valid = client.post("/input", json={"ok": True})
        invalid = client.post(
            "/input", content=b"{", headers={"content-type": "application/json"}
        )
        assert valid.json() == {"ok": True}
        assert invalid.status_code == HTTP_BAD_REQUEST
        assert invalid.json() == {"detail": "Malformed request input."}


def test_upload_storage_and_response_lifetime(tmp_path: Path) -> None:
    """Store uploaded files and stream uploads before scope cleanup.

    The filesystem provider closes resources with the application.
    """
    app = Application(tmp_path)
    app.register(FilesystemServiceProvider(tmp_path))
    kernel = Kernel(app)
    router = cast("Router", app.make(Router))
    uploads: list[UploadedFile] = []

    @inject
    async def store(request: FromContainer[Request]) -> Response:
        """Store an upload through the application filesystem.

        Args:
            request: Parsed multipart request.

        Returns:
            Stored relative path.
        """
        upload = await request.file("file")
        assert upload is not None
        assert isinstance((await request.all())["file"], UploadedFile)
        uploads.append(upload)
        path = await upload.store_as("uploads", "stored.txt")
        return Response.json({"path": path})

    @inject
    async def stream(request: FromContainer[Request]) -> object:
        """Stream an upload while request resources remain open.

        Args:
            request: Parsed multipart request.

        Returns:
            A delegated streaming response.
        """
        upload = await request.file("file")
        assert upload is not None

        async def chunks() -> AsyncIterator[bytes]:
            """Yield upload contents after handler construction.

            Yields:
                Uploaded bytes.
            """
            yield await upload.read()

        return Response.stream(chunks(), media_type="application/octet-stream")

    router.post("/upload", store)
    router.post("/stream-upload", stream)
    with TestClient(kernel.asgi) as native_client:
        client = cast("Client", native_client)
        response = client.post(
            "/upload", files={"file": ("client.txt", b"hello", "text/plain")}
        )
        assert response.json() == {"path": "uploads/stored.txt"}
        assert (
            tmp_path / "storage/app/uploads/stored.txt"
        ).read_bytes() == b"hello"
        streamed = client.post(
            "/stream-upload", files={"file": ("client.txt", b"streamed")}
        )
        assert streamed.content == b"streamed"
        with pytest.raises(ValueError, match="closed"):
            run(uploads[0].read())


def test_file_stream_empty_and_redirect_responses(tmp_path: Path) -> None:
    """Send framework response factories through native ASGI handling.

    Download headers and streaming bytes come from Starlette.
    """
    file = tmp_path / "download.txt"
    file.write_bytes(b"download")
    kernel = Kernel(Application(tmp_path))

    @kernel.asgi.get("/file")
    async def download() -> object:
        """Return a delegated file response.

        The path is selected by application code.
        """
        return Response.download(file, filename="report.txt")

    @kernel.asgi.get("/stream")
    async def stream() -> object:
        """Return a delegated chunk stream.

        The host iterates and encodes the chunks.
        """
        return Response.stream(
            iter([b"hello", " world"]), media_type="text/plain"
        )

    @kernel.asgi.get("/empty")
    async def empty() -> Response:
        """Return an empty framework response.

        The host omits the body for the status.
        """
        return Response.no_content()

    @kernel.asgi.get("/redirect")
    async def redirect() -> Response:
        """Return a framework redirect.

        The host sends the location header.
        """
        return Response.redirect("/file")

    with TestClient(kernel.asgi) as native_client:
        client = cast("Client", native_client)
        downloaded = client.get("/file")
        assert downloaded.content == b"download"
        assert "report.txt" in downloaded.headers["content-disposition"]
        assert client.get("/stream").text == "hello world"
        assert client.get("/empty").status_code == HTTP_NO_CONTENT
        assert (
            client.get("/redirect", follow_redirects=False).status_code
            == HTTP_REDIRECT
        )
