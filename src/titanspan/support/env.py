"""Provide a typed in-memory environment repository.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import TypeVar, cast, overload

from titanspan.contracts import Repository
from titanspan.support.arr import Arr

T = TypeVar("T")


class Env(Repository):
    """Manage the application environment variables.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(
        self,
        items: Mapping[str, object] | None = None,
    ) -> None:
        """Initialise the environment repository.

        This declaration defines a documented Titanspan boundary.
        """
        self._items: dict[str, object] = dict(items or {})

    def has(self, key: str) -> bool:
        """Determine if the specified environment variable exists.

        This declaration defines a documented Titanspan boundary.
        """
        return Arr.has(self._items, key)

    def __call__(self, key: str, default: object = None) -> object:
        """Read an environment value through callable syntax.

        This declaration defines a documented Titanspan boundary.
        """
        return self.get(key, default)

    @overload
    def get(
        self,
        key: str,
        default: object = None,
    ) -> object:
        """Describe scalar environment lookup.

        This overload documents access by one variable name.
        """

    @overload
    def get(
        self,
        key: list[str] | tuple[str, ...],
        default: object = None,
    ) -> dict[str, object]:
        """Describe lookup for a sequence of variable names.

        This overload documents batch access with one shared default.
        """

    @overload
    def get(
        self,
        key: Mapping[str, object],
    ) -> dict[str, object]:
        """Describe lookup with one fallback per variable.

        This overload documents mapping-based batch access.
        """

    def get(
        self,
        key: str | list[str] | tuple[str, ...] | Mapping[str, object],
        default: object = None,
    ) -> object:
        """Get one or more environment variables.

        This declaration defines a documented Titanspan boundary.
        """
        if isinstance(key, str):
            return Arr.get(self._items, key, default)

        if isinstance(key, Mapping):
            return {
                name: Arr.get(self._items, name, fallback)
                for name, fallback in key.items()
            }

        return {name: Arr.get(self._items, name, default) for name in key}

    def all(self) -> dict[str, object]:
        """Get all environment variables.

        This declaration defines a documented Titanspan boundary.
        """
        return self._items.copy()

    @overload
    def set(
        self,
        key: str,
        value: object = None,
    ) -> None:
        """Describe setting one environment variable.

        This overload documents scalar mutation.
        """

    @overload
    def set(
        self,
        key: Mapping[str, object],
    ) -> None:
        """Describe setting several environment variables.

        This overload documents mapping-based mutation.
        """

    def set(
        self,
        key: str | Mapping[str, object],
        value: object = None,
    ) -> None:
        """Set one or more environment variables.

        This declaration defines a documented Titanspan boundary.
        """
        if isinstance(key, Mapping):
            for name, item in key.items():
                Arr.set(self._items, name, item)
            return

        Arr.set(self._items, key, value)

    def prepend(self, key: str, value: object) -> None:
        """Insert a value at the start of an environment list.

        This declaration defines a documented Titanspan boundary.
        """
        if not self.has(key):
            self.set(key, [])

        target = Arr.get(self._items, key)
        if not isinstance(target, list):
            message = f"Environment variable '{key}' must be a list."
            raise TypeError(message)

        cast("list[object]", target).insert(0, value)

    def push(self, key: str, value: object) -> None:
        """Insert a value at the end of an environment list.

        This declaration defines a documented Titanspan boundary.
        """
        if not self.has(key):
            self.set(key, [])

        target = Arr.get(self._items, key)
        if not isinstance(target, list):
            message = f"Environment variable '{key}' must be a list."
            raise TypeError(message)

        cast("list[object]", target).append(value)

    def string(
        self,
        key: str,
        default: str | None = None,
    ) -> str:
        """Get an environment variable of type str.

        This declaration defines a documented Titanspan boundary.
        """
        return self._typed(key, str, default)

    def integer(
        self,
        key: str,
        default: int | None = None,
    ) -> int:
        """Get an environment variable of type int.

        This declaration defines a documented Titanspan boundary.
        """
        return self._typed(key, int, default)

    def float(
        self,
        key: str,
        default: float | None = None,
    ) -> float:
        """Get an environment variable of type float.

        This declaration defines a documented Titanspan boundary.
        """
        return self._typed(key, float, default)

    def boolean(
        self,
        key: str,
        default: bool | None = None,
    ) -> bool:
        """Get an environment variable of type bool.

        This declaration defines a documented Titanspan boundary.
        """
        return self._typed(key, bool, default)

    def list(
        self,
        key: str,
        default: list[object] | None = None,
    ) -> list[object]:
        """Get an environment variable of type list.

        This declaration defines a documented Titanspan boundary.
        """
        return self._typed(key, list, default)

    def dict(
        self,
        key: str,
        default: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Get an environment variable of type dict.

        This declaration defines a documented Titanspan boundary.
        """
        return self._typed(key, dict, default)

    def __contains__(self, key: object) -> bool:
        """Determine if the specified environment variable exists.

        This declaration defines a documented Titanspan boundary.
        """
        return isinstance(key, str) and self.has(key)

    def __getitem__(self, key: str) -> object:
        """Get the specified environment variable.

        This declaration defines a documented Titanspan boundary.
        """
        missing = object()
        value = Arr.get(self._items, key, missing)
        if value is missing:
            raise KeyError(key)
        return value

    def __setitem__(self, key: str, value: object) -> None:
        """Set the specified environment variable.

        This declaration defines a documented Titanspan boundary.
        """
        self.set(key, value)

    def __delitem__(self, key: str) -> None:
        """Delete the specified environment variable.

        This declaration defines a documented Titanspan boundary.
        """
        if not self.has(key):
            raise KeyError(key)
        Arr.forget(self._items, key)

    def __iter__(self) -> Iterator[str]:
        """Iterate over root environment keys.

        This declaration defines a documented Titanspan boundary.
        """
        return iter(self._items)

    def __len__(self) -> int:
        """Return the number of root environment keys.

        This declaration defines a documented Titanspan boundary.
        """
        return len(self._items)

    def _typed(
        self,
        key: str,
        expected: type[T],
        default: T | None = None,
    ) -> T:
        """Get an environment variable of the specified type.

        This declaration defines a documented Titanspan boundary.
        """
        if not self.has(key) and default is None:
            raise KeyError(key)

        value = self.get(key, default)

        if type(value) is not expected:
            message = (
                f"Environment variable '{key}' must be of type "
                f"'{expected.__name__}', "
                f"'{type(value).__name__}' given."
            )
            raise TypeError(message)

        return cast("T", value)

    @staticmethod
    def normalise(value: str) -> object:
        """Convert reserved environment values to Python values.

        This declaration defines a documented Titanspan boundary.
        """
        match value.lower():
            case "true" | "(true)":
                return True

            case "false" | "(false)":
                return False

            case "empty" | "(empty)":
                return ""

            case "null" | "(null)":
                return None

            case _:
                return value
