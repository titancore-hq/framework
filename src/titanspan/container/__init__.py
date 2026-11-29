"""Expose the supported dependency injection API.

Dishka owns provider resolution and the FastAPI request scope.
"""

from dishka import Provider, Scope
from dishka.integrations.fastapi import FromDishka, inject

from titanspan.container.provider import provide

__all__ = ["FromDishka", "Provider", "Scope", "inject", "provide"]
