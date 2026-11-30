"""Describe Foundation provider hooks over the shared Dishka Container.

Providers register through their application and never create a registry.
"""

from typing import Protocol, runtime_checkable

from titanspan.contracts.container import ServiceContainer


@runtime_checkable
class ServiceProvider(Protocol):
    """Describe the application-bound registration and startup hooks.

    Foundation owns provider construction, registration order, and lifecycle.
    """

    @property
    def app(self) -> ServiceContainer:
        """Return the canonical container owned by the application.

        Returns:
            The shared Dishka-backed service container.
        """
        ...

    def register(self) -> None:
        """Register services before Dishka builds its dependency graph.

        Providers use fluent registrations on the bound application.
        """
        ...

    async def boot(self) -> None:
        """Run startup work after the application graph is available.

        The application context remains active while this hook runs.
        """
        ...


@runtime_checkable
class BootableServiceProvider(ServiceProvider, Protocol):
    """Name providers that perform application startup work.

    The asynchronous hook runs once after all provider registrations.
    """


@runtime_checkable
class ShutdownableServiceProvider(ServiceProvider, Protocol):
    """Describe providers with explicit asynchronous resource cleanup.

    Dishka remains the owner of resources registered as native providers.
    """

    async def shutdown(self) -> None:
        """Finish provider-owned work before the application closes.

        Providers must not start new application resolutions during shutdown.
        """
        ...


__all__ = [
    "BootableServiceProvider",
    "ServiceProvider",
    "ShutdownableServiceProvider",
]
