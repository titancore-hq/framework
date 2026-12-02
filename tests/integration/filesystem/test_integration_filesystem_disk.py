"""Exercise local files through real framework disk operations.

All file names remain relative to the configured root.
"""

from pathlib import Path

import pytest

from titancore.filesystem import Disk

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_local_disk_round_trip(tmp_path: Path) -> None:
    """Write, copy, move, list, and delete real files.

    Missing files and unsupported URL signing surface explicit outcomes.
    """
    disk = Disk(str(tmp_path))
    assert await disk.put("nested/file.txt", "hello")
    assert await disk.get("nested/file.txt") == b"hello"
    assert await disk.size("nested/file.txt") == len(b"hello")
    assert await disk.exists("nested/file.txt")
    assert not await disk.missing("nested/file.txt")
    assert await disk.copy("nested/file.txt", "copies/file.txt")
    assert await disk.move("copies/file.txt", "moved/file.txt")
    assert await disk.move("moved/file.txt", "moved/file.txt")
    assert await disk.missing("copies/file.txt")
    assert await disk.all_files() == ["moved/file.txt", "nested/file.txt"]
    assert await disk.put("bytes", b"binary")
    assert await disk.get("bytes") == b"binary"
    assert await disk.delete("nested/file.txt")
    assert not await disk.delete("nested/file.txt")
    with pytest.raises(FileNotFoundError):
        await disk.get("missing")
    with pytest.raises(ValueError, match="Temporary URLs require"):
        await disk.temporary_url("bytes")
    await disk.close()
    await disk.close()
    with pytest.raises(RuntimeError, match="closed"):
        await disk.get("bytes")
