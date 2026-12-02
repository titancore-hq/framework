"""Test conventional API route module discovery.

Discovery evaluates only the trusted application API route file.
"""

from __future__ import annotations

from importlib.machinery import ModuleSpec
from typing import TYPE_CHECKING

import pytest

from titancore.routing import Router, discovery
from titancore.routing.exceptions import RouteDiscoveryError

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.unit


def _write_api(base_path: Path, source: str) -> None:
    """Write one temporary application API route module.

    The helper keeps route source setup consistent across failure cases.
    """
    routes = base_path / "routes"
    routes.mkdir(exist_ok=True)
    (routes / "api.py").write_text(source, encoding="utf-8")


def test_discover_api_routes_ignores_missing_route_file(tmp_path: Path) -> None:
    """Leave an empty router unchanged when no API file exists.

    Applications may omit API routes without affecting startup.
    """
    router = Router()

    discovery.discover_api_routes(tmp_path, router)

    assert router.routes == ()


def test_discover_api_routes_invokes_register_hook(tmp_path: Path) -> None:
    """Load a conventional hook and pass it the application router.

    Hook-based declarations remain an alternative to facade syntax.
    """
    _write_api(
        tmp_path,
        "def register_routes(router):\n"
        "    router.post('/hook', lambda: {'status': 'ok'})\n",
    )
    router = Router()

    discovery.discover_api_routes(tmp_path, router)

    assert router.routes[0].path == "/hook"
    assert router.routes[0].methods == ("POST",)


def test_discover_api_routes_wraps_route_module_errors(tmp_path: Path) -> None:
    """Add route-file context when module evaluation fails.

    Application errors should identify the source route file.
    """
    _write_api(tmp_path, "raise RuntimeError('boom')\n")

    with pytest.raises(RouteDiscoveryError, match="Unable to register"):
        discovery.discover_api_routes(tmp_path, Router())


def test_discover_api_routes_rejects_non_callable_hook(tmp_path: Path) -> None:
    """Reject a route module whose registration hook is not callable.

    Hooks must be ordinary synchronous callables.
    """
    _write_api(tmp_path, "register_routes = object()\n")

    with pytest.raises(RouteDiscoveryError, match="must be callable"):
        discovery.discover_api_routes(tmp_path, Router())


def test_discover_api_routes_rejects_async_hook(tmp_path: Path) -> None:
    """Reject asynchronous hooks from the synchronous discovery boundary.

    The HTTP kernel loads route declarations during synchronous setup.
    """
    _write_api(
        tmp_path,
        "async def register_routes(router):\n    return None\n",
    )

    with pytest.raises(RouteDiscoveryError, match="must be synchronous"):
        discovery.discover_api_routes(tmp_path, Router())


def test_discover_api_routes_reports_unloadable_module(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Report a route file whose import specification cannot load.

    The discovery error remains explicit instead of leaking import details.
    """
    _write_api(tmp_path, "def register_routes(router):\n    pass\n")

    def invalid_spec(_name: str, _path: object) -> ModuleSpec:
        """Return a deliberately unusable route module specification.

        The loader branch is isolated without touching the filesystem loader.
        """
        return ModuleSpec("invalid", loader=None)

    monkeypatch.setattr(
        discovery.importlib.util,
        "spec_from_file_location",
        invalid_spec,
    )

    with pytest.raises(RouteDiscoveryError, match="Unable to load"):
        discovery.discover_api_routes(tmp_path, Router())
