"""Define the provider decorator contract.

The dependency adapter uses this protocol without copying its implementation.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import ParamSpec, TypeVar

    P = ParamSpec("P")
    T = TypeVar("T")


class ProviderDecorator(Protocol):
    """Describe a typed provider decorator returned by an adapter.

    The original method and its signature remain intact.
    """

    def __call__(
        self,
        source: Callable[P, T],
        /,
    ) -> Callable[P, T]:
        """Declare a scoped provider method.

        Args:
            source: Provider method analyzed during container creation.

        Returns:
            The original provider method.
        """
        ...


__all__ = ["ProviderDecorator"]
