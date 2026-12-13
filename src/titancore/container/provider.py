"""Declare application services without exposing resolver types.

Provider declarations use framework-owned names and lifetimes.
"""

from __future__ import annotations

from inspect import getmembers, ismethod
from typing import TYPE_CHECKING, cast

from dishka import Provider as _ResolverProvider
from dishka import Scope as _ResolverScope

from titancore.container.scope import Scope

if TYPE_CHECKING:
    from collections.abc import Callable

    from titancore.contracts.container.provider_decorator import (
        ProviderDecorator,
    )


class Provider:
    """Define an application service provider at the public boundary.

    Registration adapts decorated methods to the delegated resolver.
    """

    def __init__(self) -> None:
        """Initialize framework-owned service aliases.

        Provider methods are adapted after subclass construction. Provider
        constructors take no dependencies; factories receive their services
        as injected parameters from the container graph.
        """
        self._service_aliases: list[tuple[type, object]] = []
        self._service_factories: list[
            tuple[type | Callable[..., object], Scope]
        ] = []

    def alias_service(self, service: type, key: object) -> None:
        """Expose a provided service through another container key.

        The alias resolves to the same resource and lifetime.
        """
        self._service_aliases.append((service, key))

    def provide_service(
        self, service: type | Callable[..., object], *, scope: Scope
    ) -> None:
        """Declare a class factory using the delegated constructor resolver.

        Args:
            service: Class or factory whose signature declares its dependencies.
            scope: Lifetime owning the constructed service.
        """
        self._service_factories.append((service, scope))

    def _build_native(self) -> _ResolverProvider:
        """Adapt this declaration to a native resolver provider.

        The resolver owns factory inference, scopes, and resource cleanup.
        """
        native = _ResolverProvider()
        for _, method in getmembers(self, ismethod):
            scope = getattr(method, "__titancore_scope__", None)
            if isinstance(scope, Scope):
                native.provide(
                    cast("Callable[..., object]", method),
                    scope=_RESOLVER_SCOPES[scope],
                )
        for service, scope in self._service_factories:
            native.provide(service, scope=_RESOLVER_SCOPES[scope])
        for service, key in self._service_aliases:
            native.alias(service, provides=key)
        return native


_RESOLVER_SCOPES = {
    Scope.APP: _ResolverScope.APP,
    Scope.REQUEST: _ResolverScope.REQUEST,
}


def provide(*, scope: Scope) -> ProviderDecorator:
    """Declare a provider method with a framework-owned lifetime.

    Args:
        scope: Lifetime that owns the provided service.

    Returns:
        A typed provider declaration decorator.
    """

    def declare[**P, T](source: Callable[P, T]) -> Callable[P, T]:
        """Attach a lifetime to the original provider method.

        Preserving the method retains its type annotations for the resolver.
        """
        source.__dict__["__titancore_scope__"] = scope
        return source

    return declare


def adapt_provider(provider: object) -> _ResolverProvider:
    """Adapt a framework declaration or an internal native integration.

    Native providers enter through framework integration modules only.
    """
    if isinstance(provider, Provider):
        # This join point is the only caller of the private native factory.
        return provider._build_native()  # type: ignore  # noqa: SLF001
    return cast("_ResolverProvider", provider)


__all__ = ["Provider", "Scope", "provide"]
