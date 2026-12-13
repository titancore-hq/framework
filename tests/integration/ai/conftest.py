"""Provide Redis search capabilities for real checkpoint integrations.

Checkpoint Redis is provisioned declaratively: CI supplies its service,
and local runs use the Compose checkpoint service. Fixtures only probe
candidates and fail with setup instructions when none is capable.
Ordinary cache tests retain their lightweight standalone Redis fixture.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

import httpx2
import pytest
from tests.fixtures.redis import (
    REDIS_URL_ENV,
    checkpoint_redis_candidates,
    has_checkpoint_modules,
)

from titancore.ai.providers import factory as model_module

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator


@pytest.fixture(scope="session")
def checkpoint_redis_url() -> Iterator[str]:
    """Yield the first candidate Redis offering JSON and search modules.

    Selection is independent of the plain cache fixture: the
    configured URL is probed as-is and the declared service follows.

    Yields:
        A Redis URL with JSON and search modules available.

    Raises:
        RuntimeError: If no candidate offers both modules.
    """
    configured = os.environ.get(REDIS_URL_ENV)
    for url in checkpoint_redis_candidates(configured):
        try:
            capable = has_checkpoint_modules(url)
        except ValueError as exc:
            message = f"Invalid Redis URL in {REDIS_URL_ENV}: {exc}"
            raise RuntimeError(message) from exc
        if capable:
            yield url
            return
    message = (
        "AI checkpoint tests require Redis JSON and search modules "
        "on database zero. Start the declared test service with "
        "`docker compose --profile testing up -d redis-checkpoint`, "
        "or set TITANCORE_TEST_REDIS_URL to a capable Redis server."
    )
    raise RuntimeError(message)


@pytest.fixture
def http_transport(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[[Callable[[httpx2.Request], httpx2.Response]], None]:
    """Select a real client with an in-process HTTP transport.

    Args:
        monkeypatch: Restore the client constructor after each test.

    Returns:
        A transport installer for the owning model adapter.
    """

    def install(handler: Callable[[httpx2.Request], httpx2.Response]) -> None:
        """Keep the SDK and graph real while replacing their network boundary.

        Args:
            handler: Scripted HTTP server response behavior.
        """

        def client(
            *, timeout: float, limits: httpx2.Limits
        ) -> httpx2.AsyncClient:
            """Construct the delegated client with a deterministic transport.

            Args:
                timeout: Configured request timeout.
                limits: Configured native connection pool limits.

            Returns:
                An actual HTTP client owned by the AI manager.
            """
            return httpx2.AsyncClient(
                transport=httpx2.MockTransport(handler),
                timeout=timeout,
                limits=limits,
            )

        monkeypatch.setenv("LANGSMITH_TRACING", "false")
        monkeypatch.setenv("LANGCHAIN_TRACING_V2", "false")
        monkeypatch.setattr(model_module, "AsyncClient", client)

    return install
