"""Verify upload metadata and file operations.

Starlette owns the parsed upload and its underlying file.
"""

from io import BytesIO

import pytest
from starlette.datastructures import Headers
from starlette.datastructures import UploadFile as BaseUploadedFile

from titanspan.http import UploadedFile

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


async def test_upload_metadata_and_reads() -> None:
    """Read and reposition the delegated upload.

    Closing the adapter closes its underlying file.
    """
    stream = BytesIO(b"hello")
    upload = UploadedFile(
        BaseUploadedFile(
            stream,
            filename="client.txt",
            size=len(b"hello"),
            headers=Headers({"content-type": "text/plain"}),
        )
    )
    assert upload.get_client_original_name() == "client.txt"
    assert upload.get_client_mime_type() == "text/plain"
    assert upload.get_size() == len(b"hello")
    assert await upload.read(2) == b"he"
    await upload.seek(0)
    assert await upload.read() == b"hello"
    await upload.close()
    assert stream.closed
    anonymous = UploadedFile(BaseUploadedFile(BytesIO()))
    assert anonymous.get_client_original_name() is None
    assert anonymous.get_client_mime_type() is None
    assert anonymous.get_size() is None
    await anonymous.close()


async def test_standalone_upload_requires_storage_configuration() -> None:
    """Fail explicitly when a standalone upload has no storage resolver.

    Metadata and reading remain independent of application configuration.
    """
    upload = UploadedFile(BaseUploadedFile(BytesIO(b"hello")))
    try:
        with pytest.raises(RuntimeError, match="storage is not configured"):
            await upload.store_as("documents", "file.txt")
    finally:
        await upload.close()
