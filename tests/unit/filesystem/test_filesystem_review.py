"""Verify reviewed configuration boundaries.

Invalid values must not redirect resources or couple unrelated drivers.
"""

from pathlib import Path

import pytest

from titanspan.filesystem import Disk, FilesystemManager

pytestmark = pytest.mark.unit


def test_s3_requires_bucket_with_prefix() -> None:
    """Reject an object prefix without a bucket.

    Prefixes must not become implicit bucket names.
    """
    manager = FilesystemManager(
        ".",
        {"default": "s3", "disks": {"s3": {"driver": "s3", "root": "uploads"}}},
    )
    with pytest.raises(ValueError, match="bucket"):
        manager.disk()


@pytest.mark.anyio
async def test_cleanup_closes_remaining_disks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Attempt every disk cleanup when one disk fails.

    Cleanup errors are reported together after later disks close.
    """
    manager = FilesystemManager(
        tmp_path,
        {"disks": {"one": {"driver": "local"}, "two": {"driver": "local"}}},
    )
    first = manager.disk("one")
    second = manager.disk("two")
    visited: list[Disk] = []

    async def close(disk: Disk) -> None:
        """Record disk cleanup and fail for one resource.

        Args:
            disk: Disk being released.
        """
        visited.append(disk)
        if disk is first:
            message = "backend cleanup failed"
            raise RuntimeError(message)

    monkeypatch.setattr(Disk, "close", close)
    with pytest.raises(ExceptionGroup, match="Filesystem cleanup"):
        await manager.close()
    assert visited == [first, second]
