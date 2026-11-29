"""Declare application-level registration and boot hooks.

Native Dishka providers remain the resource ownership mechanism.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from titanspan.container import Container


class ServiceProvider:
    """Register an application's services and optionally perform startup work.

    The application constructs the provider with its composition root.
    """

    def __init__(self, app: Container) -> None:
        """Bind the provider to its owning application.

        Args:
            app: Container under construction.
        """
        self.app = app

    def register(self) -> None:
        """Declare dependencies before the native graph is built.

        Override this hook to add fluent registrations.
        """

    async def boot(self) -> None:
        """Run startup work once native dependencies are available.

        Override this hook to resolve startup dependencies.
        """


__all__ = ["ServiceProvider"]
