"""Provide a typed in-memory configuration repository.

The repository stores grouped values and resolves nested operations
through the shared paths helpers.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import TypeVar, cast, overload

from titancore.contracts.config import (
    ConfigRepository as ConfigRepositoryContract,
)
from titancore.support.paths import (
    nested_forget,
    nested_get,
    nested_has,
    nested_set,
)

T = TypeVar("T")


class MappingRepository(ConfigRepositoryContract):
    """Manage application configuration with dotted array access.

    Configuration sources stay outside this repository. Callers provide a
    mapping, while the shared paths helpers own nested reads, writes, and
    deletion semantics.
    """

    _value_label = "Configuration value"

    def __init__(self, items: Mapping[str, object] | None = None) -> None:
        """Initialise the configuration repository.

        Args:
            items: Optional initial configuration values.
        """
        self._items: dict[str, object] = dict(items or {})

    def has(self, key: str) -> bool:
        """Determine whether a configuration path exists.

        Args:
            key: A direct key or dot-separated path.

        Returns:
            Whether the path exists, including when its value is ``None``.
        """
        return nested_has(self._items, key)

    def __call__(self, key: str, default: object = None) -> object:
        """Read a configuration value through callable syntax.

        Args:
            key: A direct key or dot-separated path.
            default: Fallback returned when the path is absent.

        Returns:
            The configured value or its fallback.
        """
        return self.get(key, default)

    @overload
    def get(
        self,
        key: str,
        default: object = None,
    ) -> object:
        """Describe scalar configuration lookup.

        This overload documents access by one path.
        """

    @overload
    def get(
        self,
        key: list[str] | tuple[str, ...],
        default: object = None,
    ) -> dict[str, object]:
        """Describe lookup for a sequence of paths.

        This overload documents batch access with one shared default.
        """

    @overload
    def get(
        self,
        key: Mapping[str, object],
    ) -> dict[str, object]:
        """Describe lookup with one fallback per path.

        This overload documents mapping-based batch access.
        """

    def get(
        self,
        key: str | list[str] | tuple[str, ...] | Mapping[str, object],
        default: object = None,
    ) -> object:
        """Get one or more configuration values.

        Args:
            key: One path, a sequence of paths, or fallback mapping.
            default: Fallback for a missing scalar or sequence path.

        Returns:
            The selected value or values with their fallbacks.
        """
        if isinstance(key, str):
            return nested_get(self._items, key, default)

        if isinstance(key, Mapping):
            return {
                name: nested_get(self._items, name, fallback)
                for name, fallback in key.items()
            }

        return {name: nested_get(self._items, name, default) for name in key}

    def all(self) -> dict[str, object]:
        """Return a shallow copy of the root configuration mapping.

        Returns:
            A copy whose root mutations do not alter the repository.
        """
        return self._items.copy()

    @overload
    def set(
        self,
        key: str,
        value: object = None,
    ) -> None:
        """Describe setting one configuration path.

        This overload documents scalar mutation.
        """

    @overload
    def set(
        self,
        key: Mapping[str, object],
    ) -> None:
        """Describe setting several configuration paths.

        This overload documents mapping-based mutation.
        """

    def set(
        self,
        key: str | Mapping[str, object],
        value: object = None,
    ) -> None:
        """Set one or more configuration values.

        Args:
            key: One path or a mapping of paths to values.
            value: Value for a scalar path.
        """
        if isinstance(key, Mapping):
            for name, item in key.items():
                nested_set(self._items, name, item)
            return

        nested_set(self._items, key, value)

    def prepend(self, key: str, value: object) -> None:
        """Insert a value at the start of a configuration list.

        Args:
            key: A direct key or dot-separated path.
            value: Value to insert.

        Raises:
            TypeError: If the existing value is not a list.
        """
        if not self.has(key):
            self.set(key, [])

        target = nested_get(self._items, key)
        if not isinstance(target, list):
            message = f"{self._value_label} '{key}' must be a list."
            raise TypeError(message)

        cast("list[object]", target).insert(0, value)

    def push(self, key: str, value: object) -> None:
        """Insert a value at the end of a configuration list.

        Args:
            key: A direct key or dot-separated path.
            value: Value to append.

        Raises:
            TypeError: If the existing value is not a list.
        """
        if not self.has(key):
            self.set(key, [])

        target = nested_get(self._items, key)
        if not isinstance(target, list):
            message = f"{self._value_label} '{key}' must be a list."
            raise TypeError(message)

        cast("list[object]", target).append(value)

    def string(
        self,
        key: str,
        default: str | None = None,
    ) -> str:
        """Get a configuration value of type ``str``.

        Args:
            key: A direct key or dot-separated path.
            default: Optional fallback string.

        Returns:
            The configured string.
        """
        return self._typed(key, str, default)

    def integer(
        self,
        key: str,
        default: int | None = None,
    ) -> int:
        """Get a configuration value of type ``int``.

        Args:
            key: A direct key or dot-separated path.
            default: Optional fallback integer.

        Returns:
            The configured integer.
        """
        return self._typed(key, int, default)

    def float(
        self,
        key: str,
        default: float | None = None,
    ) -> float:
        """Get a configuration value of type ``float``.

        Args:
            key: A direct key or dot-separated path.
            default: Optional fallback float.

        Returns:
            The configured float.
        """
        return self._typed(key, float, default)

    def boolean(
        self,
        key: str,
        default: bool | None = None,
    ) -> bool:
        """Get a configuration value of type ``bool``.

        Args:
            key: A direct key or dot-separated path.
            default: Optional fallback boolean.

        Returns:
            The configured boolean.
        """
        return self._typed(key, bool, default)

    def list(
        self,
        key: str,
        default: list[object] | None = None,
    ) -> list[object]:
        """Get a configuration value of type ``list``.

        Args:
            key: A direct key or dot-separated path.
            default: Optional fallback list.

        Returns:
            The configured list.
        """
        return self._typed(key, list, default)

    def dict(
        self,
        key: str,
        default: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Get a configuration value of type ``dict``.

        Args:
            key: A direct key or dot-separated path.
            default: Optional fallback dictionary.

        Returns:
            The configured dictionary.
        """
        return self._typed(key, dict, default)

    def __contains__(self, key: object) -> bool:
        """Determine whether a string configuration path exists.

        Args:
            key: Candidate configuration path.

        Returns:
            Whether the path exists.
        """
        return isinstance(key, str) and self.has(key)

    def __getitem__(self, key: str) -> object:
        """Get a configuration value using mapping syntax.

        Args:
            key: A direct key or dot-separated path.

        Returns:
            The configured value.

        Raises:
            KeyError: If the path does not exist.
        """
        missing = object()
        value = nested_get(self._items, key, missing)
        if value is missing:
            raise KeyError(key)
        return value

    def __setitem__(self, key: str, value: object) -> None:
        """Set a configuration value using mapping syntax.

        Args:
            key: A direct key or dot-separated path.
            value: Value to store.
        """
        self.set(key, value)

    def __delitem__(self, key: str) -> None:
        """Delete a configuration value using mapping syntax.

        Args:
            key: A direct key or dot-separated path.

        Raises:
            KeyError: If the path does not exist.
        """
        if not self.has(key):
            raise KeyError(key)
        nested_forget(self._items, key)

    def __iter__(self) -> Iterator[str]:
        """Iterate over root configuration keys.

        Returns:
            An iterator over root keys.
        """
        return iter(self._items)

    def __len__(self) -> int:
        """Return the number of root configuration keys.

        Returns:
            The number of root keys.
        """
        return len(self._items)

    def _typed(
        self,
        key: str,
        expected: type[T],
        default: T | None = None,
    ) -> T:
        """Get a configuration value of the specified exact type.

        Args:
            key: A direct key or dot-separated path.
            expected: Exact type required by the accessor.
            default: Optional fallback of the required type.

        Returns:
            The configured value.

        Raises:
            KeyError: If the path is missing and no default is supplied.
            TypeError: If the value has a different exact type.
        """
        if not self.has(key) and default is None:
            raise KeyError(key)

        value = self.get(key, default)
        if type(value) is not expected:
            message = (
                f"{self._value_label} '{key}' must be of type "
                f"'{expected.__name__}', '{type(value).__name__}' given."
            )
            raise TypeError(message)

        return cast("T", value)


__all__ = ["MappingRepository"]
