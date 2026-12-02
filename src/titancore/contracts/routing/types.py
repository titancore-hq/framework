"""Describe supported route actions and middleware callbacks.

Controller pairs identify a class to resolve and one named method.
"""

from collections.abc import Callable

type RouteAction = Callable[..., object] | tuple[type, str]
type RouteMiddleware = Callable[..., object]

__all__ = ["RouteAction", "RouteMiddleware"]
