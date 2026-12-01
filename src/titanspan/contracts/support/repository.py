"""Define the structural configuration repository contract.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, overload, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping


@runtime_checkable
class Repository(Protocol):
    """Define the contract for a configuration repository.

    Values remain untyped at the storage boundary and can be retrieved using
    explicit typed accessors.
    """

    def has(self, key: str) -> bool:
        """Determine if the specified configuration key exists.

        A key with a value of None is considered to exist.
        """
        ...

    @overload
    def get(
        self,
        key: str,
        default: object = None,
    ) -> object:
        """Describe scalar configuration lookup.

        This overload documents access by one key.
        """
        ...

    @overload
    def get(
        self,
        key: list[str] | tuple[str, ...],
        default: object = None,
    ) -> dict[str, object]:
        """Describe lookup for a sequence of keys.

        This overload documents batch access with one shared default.
        """
        ...

    @overload
    def get(
        self,
        key: Mapping[str, object],
    ) -> dict[str, object]:
        """Describe lookup with one fallback per key.

        This overload documents mapping-based batch access.
        """
        ...

    def get(
        self,
        key: str | list[str] | tuple[str, ...] | Mapping[str, object],
        default: object = None,
    ) -> object:
        """Get one or more configuration values.

        Return the default value if a key does not exist.
        Use the corresponding default for each key in a mapping.
        """
        ...

    def all(self) -> dict[str, object]:
        """Get all configuration items.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    @overload
    def set(
        self,
        key: str,
        value: object = None,
    ) -> None:
        """Describe setting one configuration value.

        This overload documents scalar mutation.
        """
        ...

    @overload
    def set(
        self,
        key: Mapping[str, object],
    ) -> None:
        """Describe setting several configuration values.

        This overload documents mapping-based mutation.
        """
        ...

    def set(
        self,
        key: str | Mapping[str, object],
        value: object = None,
    ) -> None:
        """Set one or more configuration values.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def prepend(self, key: str, value: object) -> None:
        """Insert a value at the start of a configuration list.

        Create an empty list if the key does not exist.
        Raise TypeError if the existing value is not a list.
        """
        ...

    def push(self, key: str, value: object) -> None:
        """Insert a value at the end of a configuration list.

        Create an empty list if the key does not exist.
        Raise TypeError if the existing value is not a list.
        """
        ...

    def string(
        self,
        key: str,
        default: str | None = None,
    ) -> str:
        """Get a configuration value of type str.

        Raise KeyError if the key does not exist and has no default.
        Raise TypeError if the value is not a string.
        """
        ...

    def integer(
        self,
        key: str,
        default: int | None = None,
    ) -> int:
        """Get a configuration value of type int.

        Raise KeyError if the key does not exist and has no default.
        Raise TypeError if the value is not an integer or is a boolean.
        """
        ...

    def float(
        self,
        key: str,
        default: float | None = None,
    ) -> float:
        """Get a configuration value of type float.

        Raise KeyError if the key does not exist and has no default.
        Raise TypeError if the value is not a float.
        """
        ...

    def boolean(
        self,
        key: str,
        default: bool | None = None,
    ) -> bool:
        """Get a configuration value of type bool.

        Raise KeyError if the key does not exist and has no default.
        Raise TypeError if the value is not a boolean.
        """
        ...

    def list(
        self,
        key: str,
        default: list[object] | None = None,
    ) -> list[object]:
        """Get a configuration value of type list.

        Raise KeyError if the key does not exist and has no default.
        Raise TypeError if the value is not a list.
        """
        ...

    def dict(
        self,
        key: str,
        default: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Get a configuration value of type dict.

        Raise KeyError if the key does not exist and has no default.
        Raise TypeError if the value is not a dictionary.
        """
        ...

    def __contains__(self, key: object) -> bool:
        """Determine if the specified configuration key exists.

        Return False if the key is not a string.
        """
        ...

    def __getitem__(self, key: str) -> object:
        """Get the specified configuration value.

        Raise KeyError if the key does not exist.
        """
        ...

    def __setitem__(self, key: str, value: object) -> None:
        """Set the specified configuration value.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def __delitem__(self, key: str) -> None:
        """Delete the specified configuration value.

        Raise KeyError if the key does not exist.
        """
        ...


__all__ = ["Repository"]
