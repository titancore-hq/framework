"""Expose the application environment repository facade.

The facade delegates environment storage and typed access to ``Env``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import ClassVar, overload

from titanspan.support import Env as Environment


class Env:
    """Provide Laravel-shaped access to the active environment repository.

    The repository remains the owner of normalization and nested access.
    """

    _repository: ClassVar[Environment | None] = None

    @classmethod
    def set_repository(cls, repository: Environment | None) -> None:
        """Set or clear the repository used by facade calls.

        Args:
            repository: Application-owned repository, or ``None`` to clear it.
        """
        cls._repository = repository

    @classmethod
    def repository(cls) -> Environment:
        """Return the active repository, creating an empty fallback.

        Returns:
            The repository used for subsequent facade operations.
        """
        if cls._repository is None:
            cls._repository = Environment()
        return cls._repository

    @classmethod
    def has(cls, key: str) -> bool:
        """Determine whether one environment path exists.

        Args:
            key: Direct or dotted environment path.

        Returns:
            Whether the path exists, including a ``None`` value.
        """
        return cls.repository().has(key)

    @overload
    @classmethod
    def get(cls, key: str, default: object = None) -> object:
        """Get one environment value through the facade.

        This overload documents scalar lookup.
        """

    @overload
    @classmethod
    def get(
        cls,
        key: list[str] | tuple[str, ...],
        default: object = None,
    ) -> dict[str, object]:
        """Get several environment values through the facade.

        This overload documents sequence lookup.
        """

    @overload
    @classmethod
    def get(cls, key: Mapping[str, object]) -> dict[str, object]:
        """Get values with one fallback per environment path.

        This overload documents mapping lookup.
        """

    @classmethod
    def get(
        cls,
        key: str | list[str] | tuple[str, ...] | Mapping[str, object],
        default: object = None,
    ) -> object:
        """Get one or more environment values.

        Args:
            key: One path, a sequence of paths, or fallback mapping.
            default: Fallback for scalar and sequence lookups.

        Returns:
            The selected value or values.
        """
        repository = cls.repository()
        if isinstance(key, str):
            return repository.get(key, default)
        if isinstance(key, Mapping):
            return repository.get(key)
        return repository.get(key, default)

    @classmethod
    def all(cls) -> dict[str, object]:
        """Return all environment values as a shallow copy.

        Returns:
            The root environment mapping.
        """
        return cls.repository().all()

    @overload
    @classmethod
    def set(cls, key: str, value: object = None) -> None:
        """Set one environment value through the facade.

        This overload documents scalar mutation.
        """

    @overload
    @classmethod
    def set(cls, key: Mapping[str, object]) -> None:
        """Set several environment values through the facade.

        This overload documents mapping mutation.
        """

    @classmethod
    def set(
        cls,
        key: str | Mapping[str, object],
        value: object = None,
    ) -> None:
        """Set one or more environment values.

        Args:
            key: One path or a mapping of paths to values.
            value: Value for a scalar path.
        """
        repository = cls.repository()
        if isinstance(key, Mapping):
            repository.set(key)
        else:
            repository.set(key, value)

    @classmethod
    def prepend(cls, key: str, value: object) -> None:
        """Insert a value at the start of an environment list.

        Args:
            key: Direct or dotted environment path.
            value: Value to insert.
        """
        cls.repository().prepend(key, value)

    @classmethod
    def push(cls, key: str, value: object) -> None:
        """Append a value to an environment list.

        Args:
            key: Direct or dotted environment path.
            value: Value to append.
        """
        cls.repository().push(key, value)

    @classmethod
    def string(cls, key: str, default: str | None = None) -> str:
        """Get a string environment value.

        Type validation remains owned by the repository.
        """
        return cls.repository().string(key, default)

    @classmethod
    def integer(cls, key: str, default: int | None = None) -> int:
        """Get an integer environment value.

        Type validation remains owned by the repository.
        """
        return cls.repository().integer(key, default)

    @classmethod
    def float(cls, key: str, default: float | None = None) -> float:
        """Get a floating-point environment value.

        Type validation remains owned by the repository.
        """
        return cls.repository().float(key, default)

    @classmethod
    def boolean(cls, key: str, default: bool | None = None) -> bool:
        """Get a boolean environment value.

        Type validation remains owned by the repository.
        """
        return cls.repository().boolean(key, default)

    @classmethod
    def list(
        cls,
        key: str,
        default: list[object] | None = None,
    ) -> list[object]:
        """Get a list environment value.

        Type validation remains owned by the repository.
        """
        return cls.repository().list(key, default)

    @classmethod
    def dict(
        cls,
        key: str,
        default: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Get a dictionary environment value.

        Type validation remains owned by the repository.
        """
        return cls.repository().dict(key, default)


__all__ = ["Env"]
