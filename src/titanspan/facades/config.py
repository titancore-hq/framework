"""Expose the application configuration repository facade.

The facade delegates every operation to the bootstrap-owned repository.
"""

from __future__ import annotations

from typing import ClassVar, cast

from titanspan.config import Repository
from titanspan.container.exceptions import ApplicationLifecycleError
from titanspan.facades.app import App
from titanspan.facades.mapping_repository import MappingRepositoryFacade


class Config(MappingRepositoryFacade):
    """Provide framework-shaped access to the active config repository.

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
    def clear_repository(cls, repository: Repository) -> None:
        """Release the repository owned by the terminating application.

        A later application can already own the standalone facade.
        """
        if cls._repository is repository:
            cls._repository = None

    @classmethod
    def repository(cls) -> Repository:
        """Return the active repository, creating an empty fallback.

        Returns:
            The repository used for subsequent facade operations.
        """
        application = App.scoped_application() or App.current_application()
        if application is not None:
            repository = application.make(Repository)
            if repository is None:
                message = (
                    "The application configuration repository is not ready."
                )
                raise ApplicationLifecycleError(message)
            return cast("Repository", repository)
        if cls._repository is None:
            cls._repository = Repository()
        return cls._repository


__all__ = ["Config"]
