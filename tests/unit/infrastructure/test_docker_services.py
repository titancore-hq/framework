"""Keep Docker Compose services aligned with GitHub Actions CI services.

Local development runs the same PostgreSQL and Redis services as the
integration job. These checks fail when the pinned images, published ports,
credentials, or health checks drift apart.
"""

from __future__ import annotations

from pathlib import Path
from typing import cast
from urllib.parse import urlsplit

import pytest
import yaml
from tests.fixtures.redis import CHECKPOINT_REDIS_URL

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[3]
INTEGRATION_JOB = "integration-tests"
DATABASE_URL = "TITANCORE_TEST_DATABASE_URL"
REDIS_URL = "TITANCORE_TEST_REDIS_URL"
POSTGRES_PORT = 5432
REDIS_PORT = 6379
HOST_POSTGRES_PORT = 55432
HOST_REDIS_PORT = 56379


def _mapping(path: Path) -> dict[str, object]:
    """Parse one repository YAML document that must be a mapping.

    Args:
        path: Repository file to load.

    Returns:
        The parsed string-keyed mapping.
    """
    value: object = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return cast("dict[str, object]", value)


def _service(name: str) -> dict[str, object]:
    """Return one Compose service definition as a mapping.

    Args:
        name: Compose service identifier.

    Returns:
        The parsed service configuration.
    """
    services = _mapping(ROOT / "compose.yaml")["services"]
    assert isinstance(services, dict)
    service = cast("dict[str, object]", services)[name]
    assert isinstance(service, dict)
    return cast("dict[str, object]", service)


def _ci_service(name: str) -> dict[str, object]:
    """Return one CI service definition as a mapping.

    Args:
        name: Service identifier from the integration job.

    Returns:
        The parsed service configuration.
    """
    jobs = _mapping(ROOT / ".github/workflows/ci.yml")["jobs"]
    assert isinstance(jobs, dict)
    job = cast("dict[str, object]", jobs)[INTEGRATION_JOB]
    assert isinstance(job, dict)
    services = cast("dict[str, object]", job)["services"]
    assert isinstance(services, dict)
    service = cast("dict[str, object]", services)[name]
    assert isinstance(service, dict)
    return cast("dict[str, object]", service)


def _ci_environment(name: str) -> str:
    """Read one integration-test environment URL from the CI workflow.

    Args:
        name: Environment variable declared by the integration job.

    Returns:
        The configured URL string.
    """
    jobs = _mapping(ROOT / ".github/workflows/ci.yml")["jobs"]
    assert isinstance(jobs, dict)
    job = cast("dict[str, object]", jobs)[INTEGRATION_JOB]
    assert isinstance(job, dict)
    environment = cast("dict[str, object]", job)["env"]
    assert isinstance(environment, dict)
    url = cast("dict[str, object]", environment)[name]
    assert isinstance(url, str)
    return url


def _checks_environment(name: str) -> str:
    """Read one checks-container environment URL from Compose.

    Args:
        name: Environment variable declared by the checks service.

    Returns:
        The configured URL string.
    """
    environment = _service("checks")["environment"]
    assert isinstance(environment, dict)
    url = cast("dict[str, object]", environment)[name]
    assert isinstance(url, str)
    return url


def test_compose_images_match_ci_services() -> None:
    """Pin the same database and cache images in both environments.

    Local Compose and CI must run the same PostgreSQL and Redis releases so
    an image upgrade cannot pass one environment and fail the other.
    """
    assert _service("postgres")["image"] == _ci_service("postgres")["image"]
    assert _service("redis")["image"] == _ci_service("redis")["image"]


def test_compose_services_publish_nonstandard_loopback_ports() -> None:
    """Publish loopback ports that leave CI ports free on the host.

    Developers commonly run PostgreSQL and Redis already, so the host
    mappings stay separate while the container ports match CI.
    """
    assert f"127.0.0.1:{HOST_POSTGRES_PORT}:{POSTGRES_PORT}" in cast(
        "list[str]", _service("postgres")["ports"]
    )
    assert f"127.0.0.1:{HOST_REDIS_PORT}:{REDIS_PORT}" in cast(
        "list[str]", _service("redis")["ports"]
    )
    assert urlsplit(_ci_environment(DATABASE_URL)).port in (
        None,
        POSTGRES_PORT,
    )
    assert urlsplit(_ci_environment(REDIS_URL)).port == REDIS_PORT
    assert (HOST_POSTGRES_PORT, HOST_REDIS_PORT) != (
        POSTGRES_PORT,
        REDIS_PORT,
    )


def test_checkpoint_redis_fallback_matches_compose_redis() -> None:
    """Probe the declared Redis service from host checkpoint tests.

    The fixture falls back to the published Redis port when the
    configured server lacks checkpoint modules, so the service and the
    Compose mapping must stay aligned.
    """
    url = urlsplit(CHECKPOINT_REDIS_URL)
    assert url.hostname == "127.0.0.1"
    assert url.port == HOST_REDIS_PORT
    assert f"127.0.0.1:{HOST_REDIS_PORT}:{REDIS_PORT}" in cast(
        "list[str]", _service("redis")["ports"]
    )


def test_checks_container_targets_the_compose_services() -> None:
    """Reuse CI credentials while addressing services by Compose name.

    The checks container reaches the services through their Compose
    hostnames but keeps the CI database and Redis database selection.
    """
    ci_database = urlsplit(_ci_environment(DATABASE_URL))
    compose_database = urlsplit(_checks_environment(DATABASE_URL))
    assert compose_database.hostname == "postgres"
    assert compose_database.port == POSTGRES_PORT
    assert compose_database.username == ci_database.username
    assert compose_database.password == ci_database.password
    assert compose_database.path == ci_database.path

    ci_redis = urlsplit(_ci_environment(REDIS_URL))
    compose_redis = urlsplit(_checks_environment(REDIS_URL))
    assert compose_redis.hostname == "redis"
    assert compose_redis.port == ci_redis.port
    assert compose_redis.path == ci_redis.path


def test_checks_container_waits_for_healthy_services() -> None:
    """Block checks until both declared services report healthy.

    Starting the gate before PostgreSQL accepts connections would make
    integration tests fail nondeterministically on a cold machine.
    """
    depends_on = _service("checks")["depends_on"]
    assert isinstance(depends_on, dict)
    for name in ("postgres", "redis"):
        dependency = cast("dict[str, object]", depends_on)[name]
        assert isinstance(dependency, dict)
        assert cast("dict[str, object]", dependency)["condition"] == (
            "service_healthy"
        )
        healthcheck = _service(name)["healthcheck"]
        assert isinstance(healthcheck, dict)
        assert cast("dict[str, object]", healthcheck)["test"]


def test_checks_container_mounts_the_repository_and_uses_its_stage() -> None:
    """Run the gate over live sources instead of a baked copy.

    The checks stage provides the Linux toolchain, while the bind mount
    lets the container lint and test the developer's working tree.
    """
    build = _service("checks")["build"]
    assert isinstance(build, dict)
    assert cast("dict[str, object]", build)["target"] == "checks"
    assert ".:/app" in cast("list[str]", _service("checks")["volumes"])
