"""Exercise S3-compatible storage against a local HTTP server.

The adapter uses the real s3fs client and object storage protocol.
"""

from asyncio import to_thread
from collections.abc import Iterator
from urllib.request import Request, urlopen

import pytest
from moto.server import ThreadedMotoServer

from titanspan.filesystem import Disk, FilesystemManager

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


@pytest.fixture
def s3_endpoint() -> Iterator[str]:
    """Start an isolated S3-compatible server.

    Yields:
        Local HTTP endpoint for this test.
    """
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=0, verbose=False)
    server.start()
    host, port = server.get_host_and_port()
    endpoint = f"http://{host}:{port}"
    try:
        request = Request(  # noqa: S310
            f"{endpoint}/test-bucket", method="PUT"
        )
        with urlopen(request, timeout=10):  # noqa: S310
            pass
        yield endpoint
    finally:
        server.stop()


async def test_s3_disk_and_presigned_url(s3_endpoint: str) -> None:
    """Read and write through the same endpoint configuration used by R2.

    A signed URL can retrieve the stored object through HTTP.
    """
    manager = FilesystemManager(
        ".",
        {
            "default": "objects",
            "disks": {
                "objects": {
                    "driver": "s3",
                    "bucket": "test-bucket",
                    "root": "prefix",
                    "options": {
                        "key": "testing",
                        "secret": "testing",  # pragma: allowlist secret
                        "client_kwargs": {
                            "endpoint_url": s3_endpoint,
                            "region_name": "us-east-1",
                        },
                    },
                },
            },
        },
    )
    disk = manager.disk()
    try:
        assert await disk.put("file.txt", b"hello")
        assert await disk.get("file.txt") == b"hello"
        assert await disk.size("file.txt") == len(b"hello")
        assert await disk.copy("file.txt", "copy.txt")
        assert await disk.move("copy.txt", "moved.txt")
        assert await disk.all_files() == ["file.txt", "moved.txt"]
        url = await disk.temporary_url("file.txt", expires=60)
        assert url.startswith(s3_endpoint)
        response = await to_thread(urlopen, url, timeout=10)
        with response:
            assert response.read() == b"hello"
        assert await disk.delete("file.txt")
        assert await disk.missing("file.txt")
    finally:
        await manager.close()
    with pytest.raises(RuntimeError, match="closed"):
        await disk.get("file.txt")
    unused = Disk("test-bucket", driver="s3")
    await unused.close()
