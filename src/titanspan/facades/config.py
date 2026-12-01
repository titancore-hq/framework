"""Expose the application configuration repository facade.

The facade delegates every operation to the bootstrap-owned repository.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import ClassVar, overload

from titanspan.config import Repository


class Config:
    """Provide Laravel-shaped access to the active config repository.

    Repository storage and nested access remain owned by ``Repository``.
    """

    _repository: ClassVar[Repository | None] = None

    @classmethod
    def set_repository(cls, repository: Repository | None) -> None:
        """Set or clear the repository used by facade calls.

        Args:
            repository: Application-owned repository, or ``None`` to clear it.
        """
        cls._repository = repository

    @classmethod
    def repository(cls) -> Repository:
        """Return the active repository, creating an empty fallback.

        Returns:
            The repository used for subsequent facade operations.
        """
        if cls._repository is None:
            cls._repository = Repository()
        return cls._repository

    @classmethod
    def has(cls, key: str) -> bool:
        """Determine whether one configuration path exists.

        Args:
            key: Direct or dotted configuration path.

        Returns:
            Whether the path exists, including a ``None`` value.
        """
        return cls.repository().has(key)

    @overload
    @classmethod
    def get(cls, key: str, default: object = None) -> object:
        """Get one configuration value through the facade.

        This overload documents scalar lookup.
        """

    @overload
    @classmethod
    def get(
        cls,
        key: list[str] | tuple[str, ...],
        default: object = None,
    ) -> dict[str, object]:
        """Get several configuration values through the facade.

        This overload documents sequence lookup.
        """

    @overload
    @classmethod
    def get(cls, key: Mapping[str, object]) -> dict[str, object]:
        """Get values with one fallback per configuration path.

        This overload documents mapping lookup.
        """

    @classmethod
    def get(
        cls,
        key: str | list[str] | tuple[str, ...] | Mapping[str, object],
        default: object = None,
    ) -> object:
        """Get one or more configuration values.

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
        """Return all configuration values as a shallow copy.

        Returns:
            The root configuration mapping.
        """
        return cls.repository().all()

    @overload
    @classmethod
    def set(cls, key: str, value: object = None) -> None:
        """Set one configuration value through the facade.

        This overload documents scalar mutation.
        """

    @overload
    @classmethod
    def set(cls, key: Mapping[str, object]) -> None:
        """Set several configuration values through the facade.

        This overload documents mapping mutation.
        """

    @classmethod
    def set(
        cls,
        key: str | Mapping[str, object],
        value: object = None,
    ) -> None:
        """Set one or more configuration values.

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
        """Insert a value at the start of a configuration list.

        Args:
            key: Direct or dotted configuration path.
            value: Value to insert.
        """
        cls.repository().prepend(key, value)

    @classmethod
    def push(cls, key: str, value: object) -> None:
        """Append a value to a configuration list.

        Args:
            key: Direct or dotted configuration path.
            value: Value to append.
        """
        cls.repository().push(key, value)

    @classmethod
    def string(cls, key: str, default: str | None = None) -> str:
        """Get a string configuration value.

        Type validation remains owned by the repository.
        """
        return cls.repository().string(key, default)

    @classmethod
    def integer(cls, key: str, default: int | None = None) -> int:
        """Get an integer configuration value.

        Type validation remains owned by the repository.
        """
        return cls.repository().integer(key, default)

    @classmethod
    def float(cls, key: str, default: float | None = None) -> float:
        """Get a floating-point configuration value.

        Type validation remains owned by the repository.
        """
        return cls.repository().float(key, default)

    @classmethod
    def boolean(cls, key: str, default: bool | None = None) -> bool:
        """Get a boolean configuration value.

        Type validation remains owned by the repository.
        """
        return cls.repository().boolean(key, default)

    @classmethod
    def list(
        cls,
        key: str,
        default: list[object] | None = None,
    ) -> list[object]:
        """Get a list configuration value.

        Type validation remains owned by the repository.
        """
        return cls.repository().list(key, default)

    @classmethod
    def dict(
        cls,
        key: str,
        default: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Get a dictionary configuration value.

        Type validation remains owned by the repository.
        """
        return cls.repository().dict(key, default)


__all__ = ["Config"]
