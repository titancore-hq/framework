"""Invoke fluent target methods while retaining their original object.

The proxy shares synchronous callback checks with the support helpers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from titancore.support.callbacks import reject_awaitable

if TYPE_CHECKING:
    from collections.abc import Callable


class HigherOrderTapProxy[T]:
    """Invoke one target method while preserving the target value.

    Fluent callbacks preserve the input value for subsequent operations.
    """

    def __init__(self, target: T) -> None:
        """Store the target value for subsequent method calls.

        Args:
            target: Object whose methods the proxy forwards.
        """
        self._target = target

    def call(self, method_name: str, *args: object, **kwargs: object) -> T:
        """Call a named target method and return the original target.

        Args:
            method_name: Name of the public method to invoke.
            *args: Positional arguments passed to the method.
            **kwargs: Keyword arguments passed to the method.
        """
        method = getattr(self._target, method_name, None)
        if not callable(method):
            raise TypeError(method_name)
        result = method(*args, **kwargs)
        reject_awaitable(result, method_name)
        return self._target

    def __getattr__(self, method_name: str) -> Callable[..., T]:
        """Create a forwarding callable for a public target method.

        Args:
            method_name: Name of the public method to invoke.
        """
        if method_name.startswith("_"):
            raise AttributeError(method_name)

        def forward(*args: object, **kwargs: object) -> T:
            """Invoke the selected target method.

            Forward arguments and return the original proxied object.
            """
            return self.call(method_name, *args, **kwargs)

        return forward


__all__ = ["HigherOrderTapProxy"]
