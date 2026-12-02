"""Expose the application environment repository facade.

The facade delegates environment storage and typed access to ``Env``.
"""

from __future__ import annotations

from typing import ClassVar, cast

from titancore.container.exceptions import ApplicationLifecycleError
from titancore.facades.app import App
from titancore.facades.mapping_repository import MappingRepositoryFacade
from titancore.support import Env as Environment


class Env(MappingRepositoryFacade):
    """Provide framework-shaped access to the active environment repository.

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
    def clear_repository(cls, repository: Environment) -> None:
        """Release the repository owned by the terminating application.

        A later application can already own the standalone facade.
        """
        if cls._repository is repository:
            cls._repository = None

    @classmethod
    def repository(cls) -> Environment:
        """Return the active repository, creating an empty fallback.

        Returns:
            The repository used for subsequent facade operations.
        """
        application = App.scoped_application() or App.current_application()
        if application is not None:
            repository = application.make(Environment)
            if repository is None:
                message = "The application environment repository is not ready."
                raise ApplicationLifecycleError(message)
            return cast("Environment", repository)
        if cls._repository is None:
            cls._repository = Environment()
        return cls._repository


__all__ = ["Env"]
