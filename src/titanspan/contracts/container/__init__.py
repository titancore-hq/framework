"""Describe the fluent container boundary over native Dishka lifecycles.

These protocols specify the framework facade and do not resolve services.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from contextlib import AbstractAsyncContextManager

    from dishka import AsyncContainer

from titanspan.contracts.container.factory import (
    ServiceExtension,
    ServiceFactory,
)
from titanspan.contracts.container.scope import Scope


@runtime_checkable
class ExecutionScope(Protocol):
    """Describe typed resolution in one live Dishka execution scope.

    The owning application closes resources through the native container.
    """

    @property
    def native(self) -> AsyncContainer:
        """Return the native resolver while this scope is valid.

        Returns:
            The Dishka container for the current execution scope.
        """
        ...

    async def make[ServiceT](self, dependency: type[ServiceT]) -> ServiceT:
        """Resolve one typed service from the active scope.

        Args:
            dependency: Registered service type.

        Returns:
            The resolved service instance.
        """
        ...


@runtime_checkable
class InstanceRegistration(Protocol):
    """Describe a prebuilt service value contributed by an application.

    Dishka providers remain responsible for adding the value to the graph.
    """

    @property
    def service(self) -> type[object]:
        """Return the service type used as the registration key.

        Returns:
            The dependency type bound to the value.
        """
        ...

    @property
    def value(self) -> object:
        """Return the application-owned service value.

        Returns:
            The value registered for the service type.
        """
        ...


@runtime_checkable
class ServiceRegistry(Protocol):
    """Describe registration methods on the fluent framework Container.

    Dishka owns dependency keys, graph compilation, resolution, and cleanup.
    """

    def bind[ServiceT](
        self,
        target: ServiceFactory[ServiceT],
        factory: ServiceFactory[ServiceT] | None = None,
    ) -> Self:
        """Register an uncached application dependency.

        Args:
            target: Service type or typed factory exposed by the graph.
            factory: Optional callable that constructs the target service.

        Returns:
            This registration facade for fluent composition.
        """
        ...

    def singleton[ServiceT](
        self,
        target: ServiceFactory[ServiceT],
        factory: ServiceFactory[ServiceT] | None = None,
    ) -> Self:
        """Register a dependency cached by the Dishka application scope.

        Args:
            target: Service type or typed factory exposed by the graph.
            factory: Optional callable that constructs the target service.

        Returns:
            This registration facade for fluent composition.
        """
        ...

    def scoped[ServiceT](
        self,
        target: ServiceFactory[ServiceT],
        factory: ServiceFactory[ServiceT] | None = None,
    ) -> Self:
        """Register a dependency cached by the request execution scope.

        Args:
            target: Service type or typed factory exposed by the graph.
            factory: Optional callable that constructs the target service.

        Returns:
            This registration facade for fluent composition.
        """
        ...

    def instance[ServiceT](
        self,
        target: type[ServiceT],
        value: ServiceT,
    ) -> Self:
        """Register an application-owned object as a service instance.

        Args:
            target: Dependency type requested by constructors.
            value: Existing service object shared by the application.

        Returns:
            This registration facade for fluent composition.
        """
        ...

    def alias(self, source: type[object], target: type[object]) -> Self:
        """Expose one registered service through an additional type.

        Args:
            source: Existing service dependency type.
            target: Additional type used to resolve that service.

        Returns:
            This registration facade for fluent composition.
        """
        ...


@runtime_checkable
class ServiceContainer(ServiceRegistry, Protocol):
    """Describe the current Dishka-backed application container API.

    This protocol does not define another provider registry or resolver.
    """

    @property
    def native(self) -> AsyncContainer:
        """Return the active native application container.

        Returns:
            The Dishka container owned by this application.
        """
        ...

    async def make[ServiceT](self, dependency: type[ServiceT]) -> ServiceT:
        """Resolve one typed application service.

        Args:
            dependency: Registered service type.

        Returns:
            The resolved service instance.
        """
        ...

    def scope(self) -> AbstractAsyncContextManager[ExecutionScope]:
        """Open one isolated request or execution scope.

        Returns:
            An async context manager that closes scope-owned resources.
        """
        ...

    async def startup(self) -> None:
        """Build the native graph before resolving application services.

        Dishka validates dependencies while creating the graph.
        """
        ...

    async def close(self) -> None:
        """Close the application graph and finalize native resources.

        Repeated close calls remain safe for an already closed container.
        """
        ...


@runtime_checkable
class AsyncServiceContainer(Protocol):
    """Describe asynchronous resolution for async-only components.

    Native sync-safe construction remains available through the full protocol.
    """

    async def make[ServiceT](self, dependency: type[ServiceT]) -> ServiceT:
        """Resolve one typed service through an async boundary.

        Args:
            dependency: Registered service type.

        Returns:
            The resolved service instance.
        """
        ...

    async def close(self) -> None:
        """Finalize resources owned by this service container.

        Cancellation and cleanup errors follow the native lifecycle.
        """
        ...


__all__ = [
    "AsyncServiceContainer",
    "ExecutionScope",
    "InstanceRegistration",
    "Scope",
    "ServiceContainer",
    "ServiceExtension",
    "ServiceFactory",
    "ServiceRegistry",
]
