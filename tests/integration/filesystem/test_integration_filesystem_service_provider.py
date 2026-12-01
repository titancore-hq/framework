"""Verify application-owned storage configuration and cleanup.

The storage facade resolves each disk through the selected application.
"""

from pathlib import Path

import pytest

from titanspan import Application
from titanspan.config import Repository
from titanspan.contracts.filesystem import (
    FilesystemManager as FilesystemManagerContract,
)
from titanspan.facades import Storage
from titanspan.filesystem import FilesystemManager, FilesystemServiceProvider

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_storage_provider_and_facade(tmp_path: Path) -> None:
    """Resolve configured disks and release them at application shutdown.

    Array aliases and contracts reach the same manager.
    """
    app = Application(tmp_path)
    app.instance(Repository, Repository())
    app.register(FilesystemServiceProvider(tmp_path))
    async with app:
        manager = await app.get(FilesystemManager)
        assert await app.get(FilesystemManagerContract) is manager
        assert await app.get("filesystem") is manager
        assert await Storage.manager() is manager
        disk = await Storage.disk()
        assert await Storage.put("file", "hello")
        assert await Storage.get("file") == b"hello"
        assert await Storage.exists("file")
        assert not await Storage.missing("file")
        assert await Storage.size("file") == len(b"hello")
        assert await Storage.copy("file", "copy")
        assert await Storage.move("copy", "moved")
        assert await Storage.all_files() == ["file", "moved"]
        with pytest.raises(ValueError, match="Temporary URLs"):
            await Storage.temporary_url("file")
        assert await Storage.delete("moved")
    with pytest.raises(RuntimeError, match="closed"):
        await disk.get("file")
    with pytest.raises(RuntimeError, match="no active application"):
        await Storage.manager()


async def test_invalid_filesystem_configuration(tmp_path: Path) -> None:
    """Reject a non-mapping filesystem section when resolved.

    The container can still shut down after a failed resolution.
    """
    app = Application(tmp_path)
    app.instance(Repository, Repository({"filesystem": []}))
    app.register(FilesystemServiceProvider(tmp_path))
    async with app:
        with pytest.raises(TypeError, match="must be a mapping"):
            await app.get(FilesystemManager)
