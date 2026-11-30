"""Register and resolve application dependencies with Dishka.

Dishka owns the graph, cache, resolution, scopes, and resource finalization.
"""

from __future__ import annotations

from asyncio import Lock
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Self

from dishka import AsyncContainer, Provider, Scope, make_async_container

from titanspan._application_context import (
    ActiveApplicationContext,
    ActiveScope,
    activate,
)

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable
    from contextlib import AbstractContextManager
    from types import TracebackType

    from dishka.provider import BaseProvider


class Container:
    """Compose native registrations before starting one application graph.

    Use the async context manager to start and close the graph.
    """

    _lifecycle_error = RuntimeError

    def __init__(
        self,
        *,
        providers: tuple[BaseProvider, ...] = (),
        context: dict[object, object] | None = None,
    ) -> None:
        """Collect the native providers used at startup.

        Args:
            providers: Optional native Dishka provider instances.
            context: Initial values for the native application scope.
        """
        self._provider = Provider()
        self._providers = providers
        self._context = context
        self._root: ActiveScope | None = None
        self._closed = False
        self._binding: (
            AbstractContextManager[ActiveApplicationContext] | None
        ) = None

    def _check_registration(self) -> None:
        """Reject changes to a started or closed graph.

        Native registrations are collected before graph construction.
        """
        if self._root is not None or self._closed:
            message = "Dependency registration must occur before startup."
            raise self._lifecycle_error(message)

    def _register[T](
        self,
        target: Callable[..., T],
        factory: Callable[..., T] | None,
        scope: Scope,
        *,
        cache: bool = True,
    ) -> Self:
        """Delegate one factory registration to the native provider.

        Args:
            target: Service class, contract, or typed factory.
            factory: Optional implementation for the target contract.
            scope: Native scope that owns the dependency.
            cache: Whether Dishka caches each resolution.

        Returns:
            This container for fluent registration.
        """
        self._check_registration()
        self._provider.provide(
            target if factory is None else factory,
            provides=None if factory is None else target,
            scope=scope,
            cache=cache,
        )
        return self

    def bind[T](
        self,
        target: Callable[..., T],
        factory: Callable[..., T] | None = None,
    ) -> Self:
        """Register an uncached application dependency.

        Args:
            target: Service class, contract, or typed factory.
            factory: Optional implementation for the target contract.

        Returns:
            This container.
        """
        return self._register(target, factory, Scope.APP, cache=False)

    def singleton[T](
        self,
        target: Callable[..., T],
        factory: Callable[..., T] | None = None,
    ) -> Self:
        """Register a dependency cached by the application scope.

        Args:
            target: Service class, contract, or typed factory.
            factory: Optional implementation for the target contract.

        Returns:
            This container.
        """
        return self._register(target, factory, Scope.APP)

    def scoped[T](
        self,
        target: Callable[..., T],
        factory: Callable[..., T] | None = None,
    ) -> Self:
        """Register a dependency cached by the native request scope.

        Args:
            target: Service class, contract, or typed factory.
            factory: Optional implementation for the target contract.

        Returns:
            This container.
        """
        return self._register(target, factory, Scope.REQUEST)

    def instance[T](self, target: type[T], value: T) -> Self:
        """Register an existing object as an application dependency.

        Args:
            target: Registered service type.
            value: Existing instance supplied by the application.

        Returns:
            This container.
        """
        return self.singleton(target, lambda: value)

    def alias(self, source: type, target: type) -> Self:
        """Resolve the target type through a native alias of the source.

        Args:
            source: Registered dependency type.
            target: Additional type that exposes the source dependency.

        Returns:
            This container.
        """
        self._check_registration()
        self._provider.alias(source, provides=target, cache=False)
        return self

    def _application_scope(self) -> ActiveScope:
        """Return the active application resolver.

        Returns:
            The Dishka application scope.
        """
        if self._root is None or self._closed:
            message = "Application services require an active container."
            raise self._lifecycle_error(message)
        return self._root

    @property
    def native(self) -> AsyncContainer:
        """Expose the started native application container.

        Returns:
            The native Dishka container.
        """
        return self._application_scope().native

    async def make[T](self, dependency: type[T]) -> T:
        """Resolve a typed service in the application scope.

        Args:
            dependency: Registered dependency type.

        Returns:
            The native resolved service.
        """
        return await self._application_scope().make(dependency)

    async def startup(self) -> None:
        """Build and validate the native container once.

        A closed container has a terminal lifetime.
        """
        if self._root is not None or self._closed:
            message = "Container startup is only available once."
            raise self._lifecycle_error(message)
        native = make_async_container(
            self._provider,
            *self._providers,
            context=self._context,
            lock_factory=Lock,
        )
        self._root = ActiveScope(
            native,
            container=self,
            application=self,
            task_bound=False,
        )

    @asynccontextmanager
    async def scope(self) -> AsyncGenerator[ActiveScope]:
        """Open a native request scope for one execution.

        Yields:
            The scoped native resolver and current facade context.
        """
        async with self.native(
            scope=Scope.REQUEST, lock_factory=Lock
        ) as native:
            active = ActiveScope(
                native,
                container=self,
                application=self,
                task_bound=True,
            )
            try:
                with activate(active):
                    yield active
            finally:
                active.invalidate()

    async def close(self) -> None:
        """Finalize native application resources.

        Closing more than once is safe.
        """
        await self._close(None)

    async def __aenter__(self) -> Self:
        """Start the container and establish its facade context.

        Returns:
            This active container.
        """
        await self.startup()
        binding = activate(self._application_scope())
        binding.__enter__()
        self._binding = binding
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close native resources and restore the prior context.

        Args:
            exc_type: Type of an exception from the body.
            exc: Exception from the body.
            traceback: Traceback from the body.
        """
        try:
            await self._close(exc)
        finally:
            if self._binding is not None:
                self._binding.__exit__(exc_type, exc, traceback)

    async def _close(self, exception: BaseException | None) -> None:
        """Close the native container and invalidate its facade context.

        Args:
            exception: Exception passed to native resource finalizers.
        """
        if self._closed:
            return
        self._closed = True
        if self._root is not None:
            native = self._root.native
            self._root.invalidate()
            await native.close(exception)


__all__ = ["Container"]
