"""Expose the supported dependency injection API.

Dishka owns provider resolution and the FastAPI request scope.
"""

from dishka import Provider, Scope

from titanspan.container.container import Container
from titanspan.container.injection import FromDishka, Inject, inject
from titanspan.container.provider import provide

__all__ = [
    "Container",
    "FromDishka",
    "Inject",
    "Provider",
    "Scope",
    "inject",
    "provide",
]
