"""Resolve configured local and S3-compatible disks.

Each application owns its disk configuration.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import cast

from titanspan.config import Repository
from titanspan.contracts.filesystem.manager import (
    FilesystemManager as FilesystemManagerContract,
)
from titanspan.filesystem.disk import Disk


class FilesystemManager(FilesystemManagerContract):
    """Resolve named disks lazily.

    Disk implementations delegate file operations to fsspec.
    """

    def __init__(
        self,
        base_path: str | Path,
        configuration: Mapping[str, object] | None = None,
    ) -> None:
        """Read configured disks relative to the application root.

        Args:
            base_path: Application root for local disk directories.
            configuration: Default disk and named disk settings.
        """
        self._base_path = Path(base_path).resolve()
        self._configuration = Repository(configuration)
        self._default = self._configuration.string("default", "local")
        self._disks: dict[str, Disk] = {}
        self._closed = False

    def disk(self, name: str | None = None) -> Disk:
        """Resolve one configured disk.

        Args:
            name: Disk name or the configured default.

        Returns:
            Cached application disk.
        """
        if self._closed:
            message = "Filesystem manager is closed."
            raise RuntimeError(message)
        selected = self._default if name is None else name
        if selected in self._disks:
            return self._disks[selected]
        disks = self._configuration.get(
            "disks", {"local": {"driver": "local", "root": "storage/app"}}
        )
        if not isinstance(disks, Mapping) or selected not in disks:
            message = f"Filesystem disk '{selected}' is not configured."
            raise ValueError(message)
        settings = cast("Mapping[str, object]", disks)[selected]
        if not isinstance(settings, Mapping):
            message = "Disk configuration must be a mapping."
            raise TypeError(message)
        values = cast("Mapping[str, object]", settings)
        settings_repository = Repository(values)
        driver = settings_repository.string("driver", "local")
        root = settings_repository.string("root", "storage/app")
        if driver == "local":
            root = str(self._base_path / root)
        elif driver == "s3":
            bucket = settings_repository.string("bucket", "")
            if not bucket.strip("/"):
                message = "S3 disks require a bucket."
                raise ValueError(message)
            root = "/".join(
                part.strip("/")
                for part in (
                    bucket,
                    settings_repository.string("root", ""),
                )
                if part
            )
        options = values.get("options", {})
        if not isinstance(options, Mapping):
            message = "Disk options must be a mapping."
            raise TypeError(message)
        disk = Disk(
            root,
            driver=driver,
            options=dict(cast("Mapping[str, object]", options)),
        )
        self._disks[selected] = disk
        return disk

    async def close(self) -> None:
        """Close disks resolved during the application lifecycle.

        Unused configurations never create backend resources.
        """
        self._closed = True
        failures: list[Exception] = []
        for disk in self._disks.values():
            try:
                await disk.close()
            except Exception as error:
                failures.append(error)
        if failures:
            msg = "Filesystem cleanup failed."
            raise ExceptionGroup(msg, failures)


__all__ = ["FilesystemManager"]
