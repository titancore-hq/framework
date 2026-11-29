"""Verify maintenance commands share the native Foundation lifecycle.

The production command catalog and application Container drive the test.
"""

import json
from http import HTTPStatus
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from titanspan.console.cli import console
from titanspan.console.testing import ConsoleTester
from titanspan.contracts.foundation import ServiceProvider
from titanspan.foundation import Application

pytestmark = pytest.mark.integration


def test_down_and_up_commands_toggle_application_state(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Persist maintenance transitions beneath the selected app root.

    Each command uses the canonical application factory and service graph.
    """

    def make_application(provider: ServiceProvider) -> Application:
        """Compose one command app with its Console provider.

        Args:
            provider: Output and nested Console services for this invocation.

        Returns:
            An unstarted application rooted at the temporary app directory.
        """
        return (
            Application.builder()
            .with_base_path(tmp_path)
            .with_service_provider(provider)
            .build()
        )

    monkeypatch.setattr(console, "_application_factory", make_application)
    marker = tmp_path / "storage" / "framework" / "maintenance"

    down = ConsoleTester(console).invoke(["down"])

    assert down.exit_code == 0
    assert json.loads(marker.read_text(encoding="ascii"))["enabled"] is True

    up = ConsoleTester(console).invoke(["up"])

    assert up.exit_code == 0
    assert marker.read_text(encoding="ascii") == "disabled"


@pytest.mark.parametrize(
    ("retry_value", "expected_retry_after"),
    [
        ("120", "120"),
        (
            "Fri, 01 Jan 2027 00:00:00 GMT",
            "Fri, 01 Jan 2027 00:00:00 GMT",
        ),
        (
            "2027-01-01T00:00:00+00:00",
            "Fri, 01 Jan 2027 00:00:00 GMT",
        ),
    ],
)
@pytest.mark.parametrize(
    ("status_value", "expected_status"),
    [
        ("429", HTTPStatus.TOO_MANY_REQUESTS),
        ("204", HTTPStatus.NO_CONTENT),
    ],
)
def test_down_options_control_live_http_and_up_restores_dispatch(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    retry_value: str,
    expected_retry_after: str,
    status_value: str,
    expected_status: HTTPStatus,
) -> None:
    """Apply Console maintenance options to a real application request.

    The persisted state carries HTTP behavior across separate app instances.
    """

    def make_application(provider: ServiceProvider) -> Application:
        """Build the command application with its native providers.

        Args:
            provider: Console services needed by command execution.

        Returns:
            An unstarted application rooted at the temporary app directory.
        """
        return (
            Application.builder()
            .with_base_path(tmp_path)
            .with_service_provider(provider)
            .build()
        )

    monkeypatch.setattr(console, "_application_factory", make_application)
    down = ConsoleTester(console).invoke(
        [
            "down",
            "--retry",
            retry_value,
            "--refresh",
            "30",
            "--redirect",
            "maintenance?source=maintenance",
            "--status",
            status_value,
        ]
    )
    assert down.exit_code == 0

    application = Application.builder().with_base_path(tmp_path).build()

    async def ready() -> dict[str, str]:
        """Expose successful route dispatch after maintenance ends.

        Middleware short circuits the handler while maintenance is active.
        """
        return {"status": "ready"}

    application.asgi.add_api_route("/ready", ready)

    with TestClient(
        application.asgi,
        follow_redirects=False,
    ) as client:
        browser = client.get("/ready", headers={"Accept": "text/html"})
        api = client.get(
            "/ready",
            headers={"Accept": "application/json"},
        )
        redirect_target = client.get(
            "/maintenance?source=maintenance",
            headers={"Accept": "text/html"},
        )
        up = ConsoleTester(console).invoke(["up"])
        available = client.get("/ready")

    assert browser.status_code == HTTPStatus.FOUND
    assert browser.headers["location"] == "/maintenance?source=maintenance"
    assert browser.headers["x-frame-options"] == "DENY"
    assert api.status_code == expected_status
    assert api.headers["retry-after"] == expected_retry_after
    assert api.headers["refresh"] == "30"
    assert api.headers["x-frame-options"] == "DENY"
    assert redirect_target.status_code == expected_status
    assert "location" not in redirect_target.headers
    assert up.exit_code == 0
    assert available.status_code == HTTPStatus.OK
    assert available.json() == {"status": "ready"}


@pytest.mark.parametrize(
    ("secret_option", "expected_secret"),
    [
        (("--secret", "deploy-token"), "deploy-token"),
        (("--with-secret",), None),
    ],
)
def test_down_secret_sets_secure_cookie_for_temporary_bypass(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    secret_option: tuple[str, ...],
    expected_secret: str | None,
) -> None:
    """Issue a scoped bypass cookie after the configured secret path.

    A separate client without the signed cookie remains in maintenance mode.
    """

    def make_application(provider: ServiceProvider) -> Application:
        """Build the command application for the isolated app directory.

        Args:
            provider: Console services needed by command execution.

        Returns:
            An unstarted application rooted at the temporary app directory.
        """
        return (
            Application.builder()
            .with_base_path(tmp_path)
            .with_service_provider(provider)
            .build()
        )

    monkeypatch.setattr(console, "_application_factory", make_application)
    down = ConsoleTester(console).invoke(["down", *secret_option])
    assert down.exit_code == 0
    prefix = "Maintenance bypass path: "
    bypass_path = next(
        line.removeprefix(prefix)
        for line in down.stdout.splitlines()
        if line.startswith(prefix)
    )
    if expected_secret is not None:
        assert bypass_path == f"/{expected_secret}"

    application = Application.builder().with_base_path(tmp_path).build()

    async def ready() -> dict[str, str]:
        """Return a successful response to an authorized request.

        The bypass cookie should restore ordinary route dispatch.
        """
        return {"status": "ready"}

    application.asgi.add_api_route("/ready", ready)

    with TestClient(
        application.asgi,
        base_url="https://testserver",
        follow_redirects=False,
    ) as client:
        bypass = client.get(bypass_path)
        available = client.get("/ready")
        tampered = client.get(
            "/ready",
            headers={
                "Cookie": ("titanspan_maintenance=9999999999.invalid-signature")
            },
        )
        expired = client.get(
            "/ready",
            headers={"Cookie": "titanspan_maintenance=1.invalid-signature"},
        )
        malformed_cookie = client.get(
            "/ready",
            headers={"Cookie": "titanspan_maintenance=invalid.signature"},
        )
        malformed_value = client.get(
            "/ready",
            headers={"Cookie": "titanspan_maintenance=invalid"},
        )

    anonymous_application = (
        Application.builder().with_base_path(tmp_path).build()
    )
    anonymous_application.asgi.add_api_route("/ready", ready)

    with TestClient(
        anonymous_application.asgi,
        follow_redirects=False,
    ) as anonymous_client:
        unavailable = anonymous_client.get("/ready")

    assert bypass.status_code == HTTPStatus.FOUND
    assert bypass.headers["location"] == "/"
    assert "httponly" in bypass.headers["set-cookie"].casefold()
    assert "secure" in bypass.headers["set-cookie"].casefold()
    assert available.status_code == HTTPStatus.OK
    assert tampered.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert expired.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert malformed_cookie.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert malformed_value.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert unavailable.status_code == HTTPStatus.SERVICE_UNAVAILABLE


@pytest.mark.parametrize(
    ("option", "value"),
    [
        ("--redirect", "https://attacker.example/maintenance"),
        ("--status", "100"),
        ("--retry", "0"),
        ("--retry", "not-a-date"),
        ("--retry", "2027-01-01T00:00:00"),
        ("--refresh", "0"),
        ("--secret", "../outside"),
    ],
)
def test_down_rejects_invalid_options_before_enabling_maintenance(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    option: str,
    value: str,
) -> None:
    """Reject unsafe policy without writing an active state marker.

    Invalid destinations and non-final status codes must fail closed.
    """

    def make_application(provider: ServiceProvider) -> Application:
        """Build the command application under the isolated temporary root.

        Args:
            provider: Console services needed by command execution.

        Returns:
            An unstarted application rooted at the temporary app directory.
        """
        return (
            Application.builder()
            .with_base_path(tmp_path)
            .with_service_provider(provider)
            .build()
        )

    monkeypatch.setattr(console, "_application_factory", make_application)
    result = ConsoleTester(console).invoke(["down", option, value])

    marker = tmp_path / "storage" / "framework" / "maintenance"
    assert result.exit_code != 0
    assert not marker.exists()
