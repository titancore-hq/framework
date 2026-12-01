"""Define the private application hooks required by the HTTP kernel.

The protocol keeps foundation HTTP composition independent of Application's
concrete implementation and native resolver types.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping
    from pathlib import Path


class ApplicationHost(Protocol):
    """Describe lifecycle and integration hooks for one HTTP host.

    Resolver access remains private while provider registration and lifecycle
    bootstrapping use the public application API.
    """

    @property
    def base_path(self) -> Path:
        """Return the trusted application root used for route discovery.

        Route files are resolved only beneath this application-owned path.
        """
        ...

    def register(self, provider: object) -> object:
        """Register one framework provider before application startup.

        Args:
            provider: Provider owned by an integration boundary.
        """
        ...

    def make(self, abstract: object) -> object:
        """Resolve one application service for framework integration.

        Args:
            abstract: Public application registration key.
        """
        ...

    def call(
        self,
        callback: Callable[..., object],
        parameters: Mapping[str, object] | None = None,
    ) -> object:
        """Resolve dependencies and invoke one application callback.

        The application container remains the only callback resolver.
        """
        ...

    def _native_container(self) -> object:
        """Return the native resolver for framework integration.

        Returns:
            The resolver object owned by the application container.
        """
        ...

    def has_been_bootstrapped(self) -> bool:
        """Determine whether application bootstrap completed.

        Returns:
            Whether the application has already run its bootstrap sequence.
        """
        ...

    def bootstrap_with(
        self,
        bootstrappers: Iterable[object],
    ) -> None:
        """Prepare application repositories before HTTP integration.

        Args:
            bootstrappers: Explicit bootstrap sequence supplied by the kernel.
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
