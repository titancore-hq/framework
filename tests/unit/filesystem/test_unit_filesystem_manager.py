"""Check filesystem configuration and root confinement.

Local and object storage roots use the same public disk selection API.
"""

from pathlib import Path

import pytest

from titancore.filesystem import Disk, FilesystemManager

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


def test_named_disks_are_cached(tmp_path: Path) -> None:
    """Resolve the default local disk beneath the application root.

    Relative paths are scoped to the configured directory.
    """
    manager = FilesystemManager(tmp_path)
    assert manager.disk() is manager.disk("local")
    assert manager.disk().path("file") == str(tmp_path / "storage/app/file")
    with pytest.raises(ValueError, match="not configured"):
        manager.disk("missing")


@pytest.mark.parametrize(
    "path", ["../escape", "/escape", "", "bad\\path", "bad\x00path"]
)
def test_disk_rejects_escaping_paths(tmp_path: Path, path: str) -> None:
    """Reject paths that cannot safely name a disk file.

    Input validation runs before backend access.
    """
    with pytest.raises(ValueError, match="within their root"):
        Disk(str(tmp_path)).path(path)


def test_symlinks_cannot_escape_disk(tmp_path: Path) -> None:
    """Resolve existing symlinks before checking root confinement.

    A link outside the disk must not expose another directory.
    """
    root = tmp_path / "root"
    root.mkdir()
    (root / "link").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="within their root"):
        Disk(str(root)).path("link/file")


@pytest.mark.parametrize(
    ("configuration", "error", "message"),
    [
        ({"disks": []}, ValueError, "not configured"),
        ({"disks": {"local": []}}, TypeError, "must be a mapping"),
        ({"disks": {"local": {"options": []}}}, TypeError, "must be a mapping"),
        (
            {"disks": {"local": {"driver": "s3"}}},
            ValueError,
            "require a bucket",
        ),
        ({"disks": {"local": {"driver": "ftp"}}}, ValueError, "Unsupported"),
    ],
)
def test_invalid_disk_configuration(
    tmp_path: Path,
    configuration: dict[str, object],
    error: type[Exception],
    message: str,
) -> None:
    """Fail invalid configuration before performing storage operations.

    Backend support is restricted to the implemented drivers.
    """
    with pytest.raises(error, match=message):
        FilesystemManager(tmp_path, configuration).disk()


async def test_closed_manager_rejects_new_disks(tmp_path: Path) -> None:
    """Prevent resource creation after manager shutdown.

    Closing an unused manager remains safe.
    """
    manager = FilesystemManager(tmp_path)
    await manager.close()
    with pytest.raises(RuntimeError, match="closed"):
        manager.disk()
