"""Test route service provider ownership and idempotent discovery.

The provider keeps route discovery tied to one application instance.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from titancore.routing import Router, RoutingServiceProvider

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.unit


def test_route_service_provider_reuses_one_router(tmp_path: Path) -> None:
    """Expose the provider router and load its API file only once.

    Repeated kernel setup should not duplicate route declarations.
    """
    provider = RoutingServiceProvider()

    first = provider.load_api_routes(tmp_path)
    second = provider.load_api_routes(tmp_path)

    assert provider.router is first
    assert first is second
    assert isinstance(first, Router)
