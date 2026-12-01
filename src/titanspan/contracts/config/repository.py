"""Define the synchronous configuration repository contract.

This boundary is documented in the owning module.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, overload, runtime_checkable

from titanspan.contracts.support.repository import Repository as BaseRepository

if TYPE_CHECKING:
    from collections.abc import Mapping


@runtime_checkable
class Repository(BaseRepository, Protocol):
    """Define typed access to application configuration values.

    This boundary is documented in the owning module.
    """

    def has(self, key: str) -> bool:
        """Determine if the specified configuration key exists.

        This boundary is documented in the owning module.
        """
        ...

    @overload
    def get(self, key: str, default: object = None) -> object:
        """Describe scalar configuration lookup.

        This boundary is documented in the owning module.
        """
        ...

    @overload
    def get(
        self,
        key: list[str] | tuple[str, ...],
        default: object = None,
    ) -> dict[str, object]:
        """Describe sequence configuration lookup.

        This boundary is documented in the owning module.
        """
        ...

    @overload
    def get(self, key: Mapping[str, object]) -> dict[str, object]:
        """Describe mapping configuration lookup.

        This boundary is documented in the owning module.
        """
        ...

    def get(
        self,
        key: str | list[str] | tuple[str, ...] | Mapping[str, object],
        default: object = None,
    ) -> object:
        """Get one or more configuration values.

        This boundary is documented in the owning module.
        """
        ...

    def all(self) -> dict[str, object]:
        """Get all configuration items.

        This boundary is documented in the owning module.
        """
        ...

    @overload
    def set(self, key: str, value: object = None) -> None:
        """Describe setting one configuration value.

        This boundary is documented in the owning module.
        """
        ...

    @overload
    def set(self, key: Mapping[str, object]) -> None:
        """Describe setting several configuration values.

        This boundary is documented in the owning module.
        """
        ...

    def set(
        self,
        key: str | Mapping[str, object],
        value: object = None,
    ) -> None:
        """Set one or more configuration values.

        This boundary is documented in the owning module.
        """
        ...

    def prepend(self, key: str, value: object) -> None:
        """Insert a value at the start of a configuration list.

        This boundary is documented in the owning module.
        """
        ...

    def push(self, key: str, value: object) -> None:
        """Insert a value at the end of a configuration list.

        This boundary is documented in the owning module.
        """
        ...

    def string(self, key: str, default: str | None = None) -> str:
        """Get a configuration value of type ``str``.

        This boundary is documented in the owning module.
        """
        ...

    def integer(self, key: str, default: int | None = None) -> int:
        """Get a configuration value of type ``int``.

        This boundary is documented in the owning module.
        """
        ...

    def float(self, key: str, default: float | None = None) -> float:
        """Get a configuration value of type ``float``.

        This boundary is documented in the owning module.
        """
        ...

    def boolean(self, key: str, default: bool | None = None) -> bool:
        """Get a configuration value of type ``bool``.

        This boundary is documented in the owning module.
        """
        ...

    def list(
        self,
        key: str,
        default: list[object] | None = None,
    ) -> list[object]:
        """Get a configuration value of type ``list``.

        This boundary is documented in the owning module.
        """
        ...

    def dict(
        self,
        key: str,
        default: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Get a configuration value of type ``dict``.

        This boundary is documented in the owning module.
        """
        ...

    def __contains__(self, key: object) -> bool:
        """Determine if a configuration key exists.

        This boundary is documented in the owning module.
        """
        ...

    def __getitem__(self, key: str) -> object:
        """Get the specified configuration value.

        This boundary is documented in the owning module.
        """
        ...

    def __setitem__(self, key: str, value: object) -> None:
        """Set the specified configuration value.

        This boundary is documented in the owning module.
        """
        ...

    def __delitem__(self, key: str) -> None:
        """Delete the specified configuration value.

        This boundary is documented in the owning module.
        """
        ...


__all__ = ["Repository"]
