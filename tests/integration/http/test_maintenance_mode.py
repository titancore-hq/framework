"""Verify maintenance policy runs before HTTP route dispatch.

The tests exercise the canonical application builder and real ASGI stack.
"""

import json
from collections.abc import Awaitable, Callable
from http import HTTPStatus
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from titanspan.foundation import Application, ApplicationBuilder
from titanspan.http import MaintenanceState

pytestmark = pytest.mark.integration
_REPLACEMENT_ERROR = "maintenance marker replacement failed"


def test_maintenance_response_precedes_size_checks_and_exempts_paths() -> None:
    """Return maintenance responses before route and size-limit handling.

    Exempt health paths remain available during an application outage.
    """
    application = (
        ApplicationBuilder(Application)
        .with_config(
            {
                "app": {"name": "maintenance"},
                "http": {
                    "server": {
                        "max_body_size": 4,
                        "maintenance_enabled": True,
                        "maintenance_retry_after": 60,
                        "maintenance_refresh": 15,
                        "maintenance_exceptions": ["/healthz"],
                    }
                },
            }
        )
        .build()
    )
    handled: list[str] = []

    def endpoint(name: str) -> Callable[[], Awaitable[dict[str, str]]]:
        """Build a route handler that records successful dispatch.

        Args:
            name: Safe route label stored in the test trace.

        Returns:
            An endpoint returning its label after execution.
        """

        async def handle() -> dict[str, str]:
            """Record execution to distinguish excluded routes.

            The recorded labels remain local to this request test.
            """
            handled.append(name)
            return {"route": name}

        return handle

    application.asgi.add_api_route(
        "/status",
        endpoint("status"),
        methods=["POST"],
    )
    application.asgi.add_api_route(
        "/healthz",
        endpoint("health"),
    )

    with TestClient(application.asgi) as client:
        unavailable = client.post("/status", content=b"12345")
        health = client.get("/healthz")

    assert unavailable.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert unavailable.headers["retry-after"] == "60"
    assert unavailable.headers["refresh"] == "15"
    assert unavailable.headers["x-frame-options"] == "DENY"
    assert health.status_code == HTTPStatus.OK
    assert health.json() == {"route": "health"}
    assert handled == ["health"]


def test_disabled_maintenance_mode_dispatches_normally() -> None:
    """Keep requests available when maintenance mode is not enabled.

    The canonical default remains non-disruptive for normal applications.
    """
    application = ApplicationBuilder(Application).build()

    async def endpoint() -> dict[str, str]:
        """Return the route's successful availability response.

        The default application remains available for normal requests.
        """
        return {"ready": "yes"}

    application.asgi.add_api_route(
        "/ready",
        endpoint,
    )

    with TestClient(application.asgi) as client:
        result = client.get("/ready")

    assert result.status_code == HTTPStatus.OK
    assert result.json() == {"ready": "yes"}


@pytest.mark.anyio
async def test_runtime_state_overrides_config_during_application_lifecycle(
    tmp_path: Path,
) -> None:
    """Toggle maintenance state while requests use one live application.

    The persisted application state takes precedence over its config default.
    """
    application = (
        ApplicationBuilder(Application)
        .with_base_path(tmp_path)
        .with_config(
            {
                "app": {"name": "runtime maintenance"},
                "http": {"server": {"maintenance_enabled": True}},
            }
        )
        .build()
    )
    state = application.container.make(MaintenanceState)

    async def endpoint() -> dict[str, bool]:
        """Return the expected readiness payload.

        Maintenance middleware controls whether this endpoint is reached.
        """
        return {"ready": True}

    application.asgi.add_api_route("/ready", endpoint)

    with TestClient(application.asgi) as client:
        initial = client.get("/ready")
        await state.disable()
        available = client.get("/ready")
        await state.enable()
        unavailable = client.get("/ready")

    assert initial.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert available.status_code == HTTPStatus.OK
    assert unavailable.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert await state.is_enabled(default=False)


@pytest.mark.anyio
async def test_runtime_down_retains_configured_retry_and_refresh(
    tmp_path: Path,
) -> None:
    """Keep configured guidance when runtime down options omit both values.

    The persisted toggle only overrides values explicitly selected by Console.
    """
    application = (
        ApplicationBuilder(Application)
        .with_base_path(tmp_path)
        .with_config(
            {
                "app": {"name": "maintenance defaults"},
                "http": {
                    "server": {
                        "maintenance_retry_after": 90,
                        "maintenance_refresh": 15,
                    }
                },
            }
        )
        .build()
    )
    state = application.container.make(MaintenanceState)
    await state.enable()

    with TestClient(application.asgi) as client:
        response = client.get("/ready")

    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert response.headers["retry-after"] == "90"
    assert response.headers["refresh"] == "15"


@pytest.mark.parametrize(
    ("marker_value", "expected"),
    [("enabled", True), ("disabled", False)],
)
@pytest.mark.anyio
async def test_legacy_state_markers_remain_readable(
    marker_value: str,
    expected: bool,
    tmp_path: Path,
) -> None:
    """Preserve state markers published before the options payload.

    Existing application storage can be upgraded without losing its toggle.
    """
    marker = tmp_path / "storage" / "framework" / "maintenance"
    marker.parent.mkdir(parents=True)
    marker.write_text(marker_value, encoding="ascii")
    application = (
        ApplicationBuilder(Application).with_base_path(tmp_path).build()
    )
    state = application.container.make(MaintenanceState)

    assert await state.is_enabled(default=False) is expected


@pytest.mark.parametrize(
    "marker_value",
    [
        "[]",
        "{}",
        json.dumps(
            {
                "enabled": True,
                "retry_after": None,
                "refresh": "15",
                "redirect": None,
                "status": 503,
                "secret": None,
            }
        ),
        json.dumps(
            {
                "enabled": True,
                "retry_after": None,
                "refresh": 0,
                "redirect": None,
                "status": 503,
                "secret": None,
            }
        ),
        json.dumps(
            {
                "enabled": True,
                "retry_after": None,
                "refresh": None,
                "redirect": "//[invalid",
                "status": 503,
                "secret": None,
            }
        ),
    ],
)
@pytest.mark.anyio
async def test_invalid_maintenance_payloads_fail_closed(
    marker_value: str,
    tmp_path: Path,
) -> None:
    """Fail closed when persisted options have an invalid JSON shape.

    Invalid external state must never disable maintenance or raise in requests.
    """
    marker = tmp_path / "storage" / "framework" / "maintenance"
    marker.parent.mkdir(parents=True)
    marker.write_text(marker_value, encoding="ascii")
    application = (
        ApplicationBuilder(Application).with_base_path(tmp_path).build()
    )
    state = application.container.make(MaintenanceState)

    assert await state.is_enabled(default=False)


@pytest.mark.anyio
async def test_corrupted_runtime_marker_fails_closed(tmp_path: Path) -> None:
    """Keep the application unavailable when its state marker is invalid.

    A malformed override must not accidentally restore request handling.
    """
    marker = tmp_path / "storage" / "framework" / "maintenance"
    marker.parent.mkdir(parents=True)
    marker.write_text("invalid", encoding="ascii")
    application = (
        ApplicationBuilder(Application).with_base_path(tmp_path).build()
    )
    state = application.container.make(MaintenanceState)

    assert await state.is_enabled(default=False)


@pytest.mark.anyio
async def test_unreadable_runtime_marker_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Treat inaccessible persisted state as maintenance mode.

    A filesystem permission error must not reopen the application.
    """
    application = (
        ApplicationBuilder(Application).with_base_path(tmp_path).build()
    )
    state = application.container.make(MaintenanceState)
    marker = tmp_path / "storage" / "framework" / "maintenance"
    original_read_text = Path.read_text

    def deny_marker_read(
        path: Path,
        encoding: str | None = None,
        errors: str | None = None,
    ) -> str:
        """Raise only for the maintenance marker read in this test.

        Other path reads continue through the standard pathlib method.
        """
        if path == marker:
            raise PermissionError from None
        return original_read_text(path, encoding=encoding, errors=errors)

    monkeypatch.setattr(Path, "read_text", deny_marker_read)

    assert await state.is_enabled(default=False)


@pytest.mark.anyio
async def test_failed_state_replace_removes_temporary_marker(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Remove the temporary marker after an atomic replacement failure.

    The original write error remains visible to the caller.
    """
    application = (
        ApplicationBuilder(Application).with_base_path(tmp_path).build()
    )
    state = application.container.make(MaintenanceState)
    marker = tmp_path / "storage" / "framework" / "maintenance"
    original_replace = Path.replace

    def fail_replace(source: Path, target: Path | str) -> Path:
        """Fail only when the temporary maintenance marker is installed.

        Other pathlib replacements continue through the standard method.
        """
        if source.parent == marker.parent and source.name.startswith(
            ".maintenance-"
        ):
            raise OSError(_REPLACEMENT_ERROR)
        return original_replace(source, target)

    monkeypatch.setattr(Path, "replace", fail_replace)

    with pytest.raises(OSError, match=_REPLACEMENT_ERROR):
        await state.enable()

    assert not marker.exists()
    assert list(marker.parent.glob(".maintenance-*")) == []
