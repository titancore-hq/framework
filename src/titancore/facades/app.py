"""Expose the current application container facade.

The facade forwards registration and resolution to the application itself.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, ClassVar, Self, TypeVar, overload

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping

    from titancore.contracts.container import Container

T = TypeVar("T")


class App:
    """Provide framework-shaped access to the active application container.

    The facade stores only the current owner; bindings remain in the container.
    """

    _application: ClassVar[Container | None] = None
    _scope: ClassVar[ContextVar[Container | None]] = ContextVar(
        "titancore_facade_application",
        default=None,
    )

    @classmethod
    @contextmanager
    def using(cls, application: Container) -> Generator[None]:
        """Select the facade owner for the current execution context.

        Nested scopes restore their previous owner when they exit.
        """
        token = cls._scope.set(application)
        try:
            yield
        finally:
            cls._scope.reset(token)

    @classmethod
    def scoped_application(cls) -> Container | None:
        """Return the owner established for the current execution context.

        Standalone facade callers may have no explicit scope.
        """
        return cls._scope.get()

    @classmethod
    def set_application(cls, application: Container | None) -> None:
        """Set or clear the application used by facade calls.

        Args:
            application: Active application container, or ``None`` to clear.
        """
        cls._application = application

    @classmethod
    def clear_application(cls, application: Container) -> None:
        """Clear the facade when its owning application shuts down.

        Args:
            application: Application that currently owns the facade.
        """
        if cls._application is application:
            cls._application = None

    @classmethod
    def application(cls) -> Container:
        """Return the active application container.

        Returns:
            The application owning facade registrations.

        Raises:
            RuntimeError: If no application has been selected.
        """
        application = cls.current_application()
        if application is None:
            message = "The App facade has no active application."
            raise RuntimeError(message)
        return application

    @classmethod
    def current_application(cls) -> Container | None:
        """Return the explicitly scoped or ambient application.

        A standalone context may have neither.
        """
        scoped = cls.scoped_application()
        return cls._application if scoped is None else scoped

    @classmethod
    def register(cls, provider: object) -> type[Self]:
        """Register one provider through the active application.

        Args:
            provider: Framework-owned provider to register.

        Returns:
            The facade class for fluent calls.
        """
        cls.application().register(provider)
        return cls

    @classmethod
    def bind(
        cls,
        abstract: object,
        concrete: object | None = None,
        *,
        shared: bool = False,
    ) -> type[Self]:
        """Register one transient or shared application binding.

        Args:
            abstract: Public registration key.
            concrete: Optional concrete class or factory.
            shared: Whether the value should be cached.

        Returns:
            The facade class for fluent calls.
        """
        cls.application().bind(abstract, concrete, shared=shared)
        return cls

    @classmethod
    def singleton(
        cls,
        abstract: object,
        concrete: object | None = None,
    ) -> type[Self]:
        """Register one shared application binding.

        The facade delegates sharing semantics to the application container.
        """
        cls.application().singleton(abstract, concrete)
        return cls

    @classmethod
    def instance(cls, abstract: object, value: object) -> type[Self]:
        """Register one existing application instance.

        The supplied value remains owned by the application container.
        """
        cls.application().instance(abstract, value)
        return cls

    @classmethod
    def rebind(
        cls,
        abstract: object,
        concrete: object | None = None,
        *,
        shared: bool = False,
    ) -> type[Self]:
        """Replace one application binding.

        Future resolutions use the replacement registration.
        """
        cls.application().rebind(abstract, concrete, shared=shared)
        return cls

    @classmethod
    def alias(cls, abstract: object, alias: object) -> type[Self]:
        """Register an alternate application key.

        The original abstract key remains the canonical registration.
        """
        cls.application().alias(abstract, alias)
        return cls

    @classmethod
    def bound(cls, abstract: object) -> bool:
        """Determine whether an application key is registered.

        The result comes directly from the active application container.
        """
        return cls.application().bound(abstract)

    @classmethod
    def make(
        cls,
        abstract: object,
        parameters: Mapping[str, object] | None = None,
    ) -> object:
        """Resolve one application binding synchronously.

        Explicit parameters are passed through to the container call API.
        """
        return cls.application().make(abstract, parameters)

    @overload
    @classmethod
    async def get(cls, abstract: type[T]) -> T:
        """Resolve one typed application binding asynchronously.

        The overload preserves the requested concrete type for callers.
        """

    @overload
    @classmethod
    async def get(cls, abstract: object) -> object:
        """Resolve one untyped application binding asynchronously.

        String and non-type registration keys remain supported.
        """

    @classmethod
    async def get(cls, abstract: object) -> object:
        """Resolve one application binding asynchronously.

        Construction remains delegated to the active application container.
        """
        return await cls.application().get(abstract)

    @classmethod
    def call(
        cls,
        callback: Callable[..., object],
        parameters: Mapping[str, object] | None = None,
    ) -> object:
        """Invoke a callback with application-resolved arguments.

        Explicit parameter values take precedence over container resolution.
        """
        return cls.application().call(callback, parameters)


__all__ = ["App"]
