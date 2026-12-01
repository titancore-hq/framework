"""Declare application services without exposing resolver types.

Provider declarations use framework-owned names and lifetimes.
"""

from typing import TYPE_CHECKING, cast

from dishka import Provider as _ResolverProvider
from dishka import Scope as _ResolverScope

# The native overload currently exposes partially unknown types.
from dishka import (
    provide as _resolver_provide,  # pyright: ignore[reportUnknownVariableType]
)

from titanspan.container.scope import Scope
from titanspan.contracts.container.provider_decorator import ProviderDecorator

if TYPE_CHECKING:
    from collections.abc import Callable


class Provider(_ResolverProvider):
    """Define an application service provider at the public boundary.

    The delegated resolver remains an implementation detail of this base
    class; applications use the generic provider name and decorator.
    """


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
    provider_factory = cast(
        "Callable[..., ProviderDecorator]",
        _resolver_provide,
    )
    return provider_factory(scope=_RESOLVER_SCOPES[scope])


__all__ = ["Provider", "Scope", "provide"]
