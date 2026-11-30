"""Declare application-level registration and boot hooks.

Native Dishka providers remain the resource ownership mechanism.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    from titanspan.container import Container


class ServiceProvider:
    """Register an application's services and optionally perform startup work.

    The application constructs the provider with its composition root.
    """

    def __init__(self, app: Container | None = None) -> None:
        """Bind the provider to its owning application.

        Args:
            app: Container under construction, when already available.
        """
        self._app = app

    @property
    def app(self) -> Container:
        """Return the application that owns this provider.

        Returns:
            The canonical framework container.

        Raises:
            RuntimeError: If Foundation has not bound this provider yet.
        """
        if self._app is None:
            message = "The service provider is not bound to an application."
            raise RuntimeError(message)
        return self._app

    def bind(self, app: Container) -> Self:
        """Bind an unbound provider to one application exactly once.

        Args:
            app: The application that will register this provider.

        Returns:
            This provider for application composition.

        Raises:
            RuntimeError: If the provider already belongs to another app.
        """
        if self._app is not None and self._app is not app:
            message = "A service provider cannot be shared across apps."
            raise RuntimeError(message)
        self._app = app
        return self

    def register(self) -> None:
        """Declare dependencies before the native graph is built.

        Override this hook to add fluent registrations.
        """

    async def boot(self) -> None:
        """Run startup work once native dependencies are available.

        Override this hook to resolve startup dependencies.
        """

    async def shutdown(self) -> None:
        """Release provider-owned resources before Dishka closes.

        Native providers remain responsible for their own finalizers. This
        hook is for resources coordinated by an application provider.
        """


__all__ = ["ServiceProvider"]
