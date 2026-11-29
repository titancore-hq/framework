"""Expose selected Dishka APIs for application dependency injection.

Dishka owns provider declarations, dependency resolution, and lifecycle
scopes. These exports keep applications on the framework dependency boundary.
"""

from collections.abc import Callable
from typing import ParamSpec, Protocol, TypeVar, cast

from dishka import Provider, Scope

# Dishka's overload currently exposes partially unknown provider types.
from dishka import (
    provide as _dishka_provide,  # pyright: ignore[reportUnknownVariableType]
)
from dishka.dependency_source import CompositeDependencySource
from dishka.integrations.fastapi import FromDishka, inject

P = ParamSpec("P")
T = TypeVar("T")


class _ProviderDecorator(Protocol):
    """Type Dishka's decorator result without copying its implementation.

    Dishka returns a dependency-source descriptor for a provider method.
    """

    def __call__(
        self,
        source: Callable[P, T],
        /,
    ) -> CompositeDependencySource:
        """Convert a typed provider method into a Dishka source descriptor.

        Args:
            source: Provider method analyzed by Dishka at container creation.

        Returns:
            Dishka's descriptor for registration in a provider instance.
        """
        ...


def provide(*, scope: Scope) -> _ProviderDecorator:
    """Declare a dependency through Dishka's provider decorator.

    Args:
        scope: Dishka scope that owns the provided service.

    Returns:
        Dishka's provider decorator with a precise method signature.
    """
    # Dishka's overloaded decorator currently exposes partially unknown types.
    provider_factory = cast(
        "Callable[..., _ProviderDecorator]",
        _dishka_provide,
    )
    return provider_factory(scope=scope)


__all__ = ["FromDishka", "Provider", "Scope", "inject", "provide"]
