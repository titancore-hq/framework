"""Expose selected Dishka APIs for application dependency injection.

Dishka owns provider declarations, dependency resolution, and lifecycle
scopes. These exports keep applications on the framework dependency boundary.
"""

from typing import TYPE_CHECKING, cast

from dishka import Provider, Scope

# Dishka's overload currently exposes partially unknown provider types.
from dishka import (
    provide as _dishka_provide,  # pyright: ignore[reportUnknownVariableType]
)
from dishka.integrations.fastapi import FromDishka, inject

from titanspan.contracts.provider_decorator import ProviderDecorator

if TYPE_CHECKING:
    from collections.abc import Callable


def provide(*, scope: Scope) -> ProviderDecorator:
    """Declare a dependency through Dishka's provider decorator.

    Args:
        scope: Dishka scope that owns the provided service.

    Returns:
        Dishka's provider decorator with a precise method signature.
    """
    # Dishka's overloaded decorator currently exposes partially unknown types.
    provider_factory = cast(
        "Callable[..., ProviderDecorator]",
        _dishka_provide,
    )
    return provider_factory(scope=scope)


__all__ = ["FromDishka", "Provider", "Scope", "inject", "provide"]
