"""Load the conventional application API route module.

Only the trusted ``routes/api.py`` file belongs to the HTTP kernel.
"""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
import sys
from importlib.machinery import ModuleSpec
from typing import TYPE_CHECKING

from titancore.routing.context import router_context
from titancore.routing.exceptions import (
    ASYNC_HOOK_ERROR,
    INVALID_HOOK_ERROR,
    ROUTE_LOAD_ERROR,
    ROUTE_REGISTER_ERROR,
    RouteDiscoveryError,
)

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

    from titancore.routing.router import Router

_REGISTER_HOOK = "register_routes"


def discover_api_routes(
    base_path: Path, router: Router, source: Path | None = None
) -> None:
    """Load the conventional API routes file when the application provides it.

    Args:
        base_path: Trusted application root containing ``routes``.
        router: Router receiving declarations from the file.
        source: Custom routes file path, or ``None`` for the
            conventional ``routes/api.py`` location.
    """
    candidate = (
        source if source is not None else base_path / "routes" / "api.py"
    )
    if candidate.is_file():
        _load_route_module(candidate, base_path, router)


def _load_route_module(
    path: Path,
    base_path: Path,
    router: Router,
) -> None:
    """Evaluate one trusted route file with its active facade.

    Args:
        path: Route file under the application root.
        base_path: Application root used for absolute app imports.
        router: Router receiving declarations from the file.

    Raises:
        RuntimeError: If loading or registration fails.
    """
    package_name = _temporary_package_name(path, router)
    _install_route_package(package_name, path.parent)

    module_name = f"{package_name}.{path.stem}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        _remove_route_package(package_name)
        raise RouteDiscoveryError(ROUTE_LOAD_ERROR + str(path))

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    root_text = str(base_path)
    root_added = root_text not in sys.path

    if root_added:
        sys.path.insert(0, root_text)

    try:
        with router_context(router):
            spec.loader.exec_module(module)
            _register_hook(module, router)
    except Exception as error:
        if isinstance(error, RouteDiscoveryError):
            raise
        raise RouteDiscoveryError(ROUTE_REGISTER_ERROR + str(path)) from error
    finally:
        _remove_route_package(package_name)
        if root_added:
            sys.path.remove(root_text)


def _register_hook(module: ModuleType, router: Router) -> None:
    """Invoke an optional conventional ``register_routes`` hook.

    Modules may instead use the active ``Route`` facade at import time.
    """
    hook = getattr(module, _REGISTER_HOOK, None)
    if hook is None:
        return

    if not callable(hook):
        raise RouteDiscoveryError(INVALID_HOOK_ERROR)

    result = hook(router)
    if inspect.isawaitable(result):
        if inspect.iscoroutine(result):
            result.close()
        raise RouteDiscoveryError(ASYNC_HOOK_ERROR)


def _temporary_package_name(path: Path, router: Router) -> str:
    """Create a private package name for relative route imports.

    The router identity keeps separate application instances isolated.
    """
    identity = f"{path.resolve()}:{id(router)}".encode()
    digest = hashlib.sha256(identity).hexdigest()[:16]
    return f"_titancore_routes_{digest}"


def _install_route_package(name: str, directory: Path) -> ModuleType:
    """Install a temporary namespace package for one route directory.

    The package lets route modules use relative imports safely.
    """
    package_spec = ModuleSpec(name, loader=None, is_package=True)
    package_spec.submodule_search_locations = [str(directory)]
    package = importlib.util.module_from_spec(package_spec)
    sys.modules[name] = package
    return package


def _remove_route_package(name: str) -> None:
    """Remove a temporary route package and all loaded children.

    Registered callables retain their globals after module cleanup.
    """
    for module_name in tuple(sys.modules):
        if module_name == name or module_name.startswith(f"{name}."):
            sys.modules.pop(module_name, None)


__all__ = ["discover_api_routes"]
