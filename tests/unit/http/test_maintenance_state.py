"""Verify maintenance value validation and cookie signature boundaries.

These cases cover typed public state and an untrusted cookie parser branch.
"""

from typing import cast

import pytest

from titanspan.http.maintenance import MaintenanceMode

pytestmark = pytest.mark.unit


def test_maintenance_mode_rejects_invalid_runtime_field_types() -> None:
    """Reject dynamically supplied values that violate the typed state.

    Explicit casts let the test exercise runtime boundaries outside normal
    statically checked callers.
    """
    with pytest.raises(ValueError, match="enabled state"):
        MaintenanceMode(enabled=cast("bool", 1))
    with pytest.raises(ValueError, match="retry guidance"):
        MaintenanceMode(enabled=True, retry_after=cast("str", 1))
    with pytest.raises(ValueError, match="refresh"):
        MaintenanceMode(enabled=True, refresh=cast("int", True))
    with pytest.raises(ValueError, match="status"):
        MaintenanceMode(enabled=True, status=cast("int", True))


def test_maintenance_mode_rejects_empty_or_control_retry_values() -> None:
    """Prevent invalid Retry-After header values from reaching responses.

    Empty and control-containing values cannot be written by the state service.
    """
    with pytest.raises(ValueError, match="retry guidance"):
        MaintenanceMode(enabled=True, retry_after="")
    with pytest.raises(ValueError, match="contains controls"):
        MaintenanceMode(enabled=True, retry_after="120\nInjected: yes")


@pytest.mark.parametrize(
    "redirect",
    [
        "",
        "//attacker.example",
        "https://attacker.example/",
        "/../private",
        "/%2e%2e/private",
        "//[invalid",
    ],
)
def test_maintenance_mode_rejects_unsafe_redirects(
    redirect: str,
) -> None:
    """Reject external, malformed, and path-traversal redirect values.

    Only a rooted, application-local destination may enter persisted state.
    """
    with pytest.raises(ValueError, match="application-local paths"):
        MaintenanceMode(enabled=True, redirect=redirect)
