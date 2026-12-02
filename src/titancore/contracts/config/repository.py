"""Define the synchronous configuration repository contract.

Configuration lookups support nested paths using dot notation.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, overload, runtime_checkable

from titancore.contracts.support.repository import Repository as BaseRepository

if TYPE_CHECKING:
    from collections.abc import Mapping


@runtime_checkable
class ConfigRepository(BaseRepository[bool], Protocol):
    """Define typed access to application configuration values.

    Configuration lookups support nested paths using dot notation.
    """

    @overload
    def get(self, key: str, default: object = None) -> object:
        """Describe scalar configuration lookup.

        Args:
            key: Key used to look up the value.
            default: Fallback returned when the key is absent.
        """
        ...

    @overload
    def get(
        self,
        key: list[str] | tuple[str, ...],
        default: object = None,
    ) -> dict[str, object]:
        """Describe sequence configuration lookup.

        Args:
            key: Key used to look up the value.
            default: Fallback returned when the key is absent.
        """
        ...

    @overload
    def get(self, key: Mapping[str, object]) -> dict[str, object]:
        """Describe mapping configuration lookup.

        Args:
            key: Key used to look up the value.
        """
        ...

    def get(
        self,
        key: str | list[str] | tuple[str, ...] | Mapping[str, object],
        default: object = None,
    ) -> object:
        """Get one or more configuration values.

        Args:
            key: Key used to look up the value.
            default: Fallback returned when the key is absent.
        """
        ...

    def all(self) -> dict[str, object]:
        """Get all configuration items.

        Returns:
            The configuration values as a mapping.
        """
        ...

    @overload
    def set(self, key: str, value: object = None) -> None:
        """Describe setting one configuration value.

        Args:
            key: Key used to look up the value.
            value: Value supplied to the operation.
        """
        ...

    @overload
    def set(self, key: Mapping[str, object]) -> None:
        """Describe setting several configuration values.

        Args:
            key: Key used to look up the value.
        """
        ...

    def set(
        self,
        key: str | Mapping[str, object],
        value: object = None,
    ) -> None:
        """Set one or more configuration values.

        Args:
            key: Key used to look up the value.
            value: Value supplied to the operation.
        """
        ...

    def prepend(self, key: str, value: object) -> None:
        """Insert a value at the start of a configuration list.

        Args:
            key: Key used to look up the value.
            value: Value supplied to the operation.
        """
        ...

    def push(self, key: str, value: object) -> None:
        """Insert a value at the end of a configuration list.

        Args:
            key: Key used to look up the value.
            value: Value supplied to the operation.
        """
        ...

    def string(self, key: str, default: str | None = None) -> str:
        """Get a configuration value of type ``str``.

        Args:
            key: Key used to look up the value.
            default: Fallback returned when the key is absent.
        """
        ...

    def integer(self, key: str, default: int | None = None) -> int:
        """Get a configuration value of type ``int``.

        Args:
            key: Key used to look up the value.
            default: Fallback returned when the key is absent.
        """
        ...

    def float(self, key: str, default: float | None = None) -> float:
        """Get a configuration value of type ``float``.

        Args:
            key: Key used to look up the value.
            default: Fallback returned when the key is absent.
        """
        ...

    def boolean(self, key: str, default: bool | None = None) -> bool:
        """Get a configuration value of type ``bool``.

        Args:
            key: Key used to look up the value.
            default: Fallback returned when the key is absent.
        """
        ...

    def list(
        self,
        key: str,
        default: list[object] | None = None,
    ) -> list[object]:
        """Get a configuration value of type ``list``.

        Args:
            key: Key used to look up the value.
            default: Fallback returned when the key is absent.
        """
        ...

    def dict(
        self,
        key: str,
        default: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Get a configuration value of type ``dict``.

        Args:
            key: Key used to look up the value.
            default: Fallback returned when the key is absent.
        """
        ...

    def __contains__(self, key: object) -> bool:
        """Determine if a configuration key exists.

        Args:
            key: Key used to look up the value.
        """
        ...

    def __getitem__(self, key: str) -> object:
        """Get the specified configuration value.

        Args:
            key: Key used to look up the value.
        """
        ...

    def __setitem__(self, key: str, value: object) -> None:
        """Set the specified configuration value.

        Args:
            key: Key used to look up the value.
            value: Value supplied to the operation.
        """
        ...

    def __delitem__(self, key: str) -> None:
        """Delete the specified configuration value.

        Args:
            key: Key used to look up the value.
        """
        ...


__all__ = ["ConfigRepository"]
