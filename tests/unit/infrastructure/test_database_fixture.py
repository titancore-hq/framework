"""Test local PostgreSQL URL selection for integration fixtures.

The fixture should remain explicit in CI and convenient for local runs.
"""

from __future__ import annotations

from tempfile import gettempdir

import pytest
from tests.fixtures import postgres

pytestmark = pytest.mark.unit


def _local_database_available() -> str | None:
    """Return a simulated local database URL.

    The helper stands in for a reachable local PostgreSQL socket.
    """
    return f"postgresql+psycopg://jerome@/titancore_test?host={gettempdir()}"


def _local_database_unavailable() -> None:
    """Report a simulated unavailable local database result.

    The helper stands in for a machine without a local PostgreSQL server.
    """


def test_resolve_postgres_url_prefers_explicit_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Use the caller-provided URL when the environment defines one.

    CI and developer overrides must remain authoritative.
    """
    monkeypatch.setenv(
        "TITANCORE_TEST_DATABASE_URL",
        "postgresql+psycopg://configured/test",
    )

    assert (
        postgres.resolve_postgres_url()
        == "postgresql+psycopg://configured/test"
    )


def test_resolve_postgres_url_uses_detected_local_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Build a local socket URL when PostgreSQL is available.

    Local developers should not need to export a variable for every run.
    """
    monkeypatch.delenv("TITANCORE_TEST_DATABASE_URL", raising=False)
    monkeypatch.setattr(
        postgres,
        "local_postgres_url",
        _local_database_available,
    )

    url = postgres.resolve_postgres_url()

    assert url is not None
    assert url.startswith("postgresql+psycopg://")
    assert "titancore_test" in url


def test_resolve_postgres_url_returns_none_without_local_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Leave infrastructure-backed tests skippable without a local server.

    Developers without PostgreSQL can still run the unit-only target.
    """
    monkeypatch.delenv("TITANCORE_TEST_DATABASE_URL", raising=False)
    monkeypatch.setattr(
        postgres,
        "local_postgres_url",
        _local_database_unavailable,
    )

    assert postgres.resolve_postgres_url() is None
