"""Define the private application hooks required by the HTTP kernel.

The protocol keeps foundation HTTP composition independent of Application's
concrete implementation and native resolver types.
"""

from __future__ import annotations

from typing import Protocol


class ApplicationHost(Protocol):
    """Describe lifecycle and integration hooks for one HTTP host.

    The hooks are intentionally private implementation boundaries rather than
    user-facing service registration methods.
    """

    def _add_provider(self, provider: object) -> None:
        """Add one framework provider before application startup.

        Args:
            provider: Provider owned by an integration boundary.
        """
        ...

    def _native_container(self) -> object:
        """Return the native resolver for framework integration.

        Returns:
            The resolver object owned by the application container.
        """
        ...

    def bootstrap(self) -> None:
        """Prepare application repositories before HTTP integration.

        Bootstrap runs before the native resolver is handed to FastAPI.
        """
        ...

    async def startup(self) -> None:
        """Start the application lifecycle before serving requests.

        Startup prepares repositories and application-scoped services.
        """
        ...

    async def shutdown(self) -> None:
        """Stop the application lifecycle after serving requests.

        Shutdown releases application-owned resources.
        """
        ...


__all__ = ["ApplicationHost"]
