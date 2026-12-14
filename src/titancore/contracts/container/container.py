"""Define the framework-shaped application container contract.

The contract keeps application code independent of the resolver used by the
framework internally.
"""

from __future__ import annotations

from typing import (
    TYPE_CHECKING,
    Protocol,
    Self,
    TypeVar,
    overload,
    runtime_checkable,
)

T = TypeVar("T")

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping
    from types import TracebackType

    from dishka import AsyncContainer


@runtime_checkable
class Container(Protocol):
    """Define registrations, resolution, and lifecycle operations.

    Implementations may delegate all construction to a native resolver.
    """

    def __getitem__(self, abstract: object, /) -> object:
        """Resolve a registration through array-style container access.

        Array-style access is a shorthand for synchronous resolution.
        """
        ...

    def __setitem__(self, abstract: object, value: object) -> None:
        """Register an instance through array-style container access.

        Array-style assignment is a shorthand for instance registration.
        """
        ...

    def register(self, provider: object, *providers: object) -> Self:
        """Register related providers atomically before container startup.

        Provider construction remains delegated to the configured resolver.
        """
        ...

    @property
    def services(self) -> Self:
        """Return the active public services facade.

        The facade is available after container startup.
        """
        ...

    def bind(
        self,
        abstract: object,
        concrete: object | None = None,
        *,
        shared: bool = False,
    ) -> Self:
        """Register a transient or shared concrete implementation.

        The return value supports fluent application composition.
        """
        ...

    def singleton(
        self,
        abstract: object,
        concrete: object | None = None,
    ) -> Self:
        """Register a shared concrete implementation.

        Shared values are reused for subsequent resolutions.
        """
        ...

    def instance(self, abstract: object, value: object) -> Self:
        """Register an already-created instance.

        Every resolution returns the supplied object.
        """
        ...

    def rebind(
        self,
        abstract: object,
        concrete: object | None = None,
        *,
        shared: bool = False,
    ) -> Self:
        """Replace an existing registration.

        Future resolutions use the replacement concrete implementation.
        """
        ...

    def bind_if(
        self,
        abstract: object,
        concrete: object | None = None,
        *,
        shared: bool = False,
    ) -> Self:
        """Register a binding only when its key is not already bound.

        Existing registrations remain unchanged.
        """
        ...

    def singleton_if(
        self,
        abstract: object,
        concrete: object | None = None,
    ) -> Self:
        """Register a singleton only when its key is not already bound.

        Existing registrations remain unchanged.
        """
        ...

    def alias(self, abstract: object, alias: object) -> Self:
        """Register an alternate key for an existing abstract key.

        The original registration remains the canonical key.
        """
        ...

    def bound(self, abstract: object) -> bool:
        """Determine whether an abstract key has a registration.

        Context values count as registrations at the public boundary.
        """
        ...

    def resolved(self, abstract: object) -> bool:
        """Determine whether an abstract key has been resolved.

        Instance registrations are resolved immediately.
        """
        ...

    def make(
        self,
        abstract: object,
        parameters: Mapping[str, object] | None = None,
    ) -> object:
        """Resolve an abstract key synchronously.

        Construction remains delegated to the configured resolver.
        """
        ...

    @overload
    async def get(self, abstract: type[T]) -> T:
        """Resolve a typed abstract key asynchronously.

        This overload preserves the concrete return type for callers.
        """
        ...

    @overload
    async def get(self, abstract: object) -> object:
        """Resolve an untyped abstract key asynchronously.

        This overload supports string and non-type abstract keys.
        """
        ...

    async def get(self, abstract: object) -> object:
        """Resolve an abstract key asynchronously.

        The implementation returns the resolver's native result.
        """
        ...

    def call(
        self,
        callback: Callable[..., object],
        parameters: Mapping[str, object] | None = None,
    ) -> object | Awaitable[object]:
        """Invoke a callback with explicitly supplied or resolved arguments.

        Missing typed arguments are resolved from the container.
        """
        ...

    def forget_instance(self, abstract: object) -> Self:
        """Forget one instance or singleton registration.

        The next resolution can create a fresh value.
        """
        ...

    def flush(self) -> Self:
        """Forget all public bindings and aliases.

        Constructor context remains available after the flush.
        """
        ...

    def native_container(self) -> AsyncContainer:
        """Return the native resolver for framework integration code.

        Only framework integration boundaries call this handoff.

        Returns:
            The delegated resolver instance.
        """
        ...

    async def startup(self) -> None:
        """Start the application container.

        Startup makes application-scoped services available.
        """
        ...

    async def shutdown(self) -> None:
        """Shut down the application container.

        Shutdown is terminal for the container lifecycle.
        """
        ...

    async def __aenter__(self) -> Self:
        """Start the container for an asynchronous context.

        The active facade is returned to the context body.
        """
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Shut down the container for an asynchronous context.

        Context exceptions are passed through unchanged.
        """
        ...


__all__ = ["Container"]
