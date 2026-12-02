"""Provide Redis search capabilities for real checkpoint integrations.

Ordinary cache tests retain their lightweight standalone Redis fixture.
"""

from __future__ import annotations

import shutil
import subprocess
import time
from typing import TYPE_CHECKING, cast
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import httpx2
import pytest
from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionError

from titancore.ai.providers import factory as model_module

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

CHECKPOINT_REDIS_IMAGE = "redis:8.2.2-alpine"


@pytest.fixture(scope="session")
def checkpoint_redis_url(redis_url: str) -> Iterator[str]:
    """Reuse capable Redis or start a disposable checkpoint test server.

    Args:
        redis_url: Existing cache fixture's Redis connection URL.

    Yields:
        A Redis URL with JSON and search modules available.
    """
    # redis-py combines sync and async return annotations at this boundary.
    from_url = cast(
        "Callable[..., Redis]",
        Redis.from_url,  # pyright: ignore[reportUnknownMemberType]
    )
    # Redis Search indexes only database zero; query DB overrides URL paths.
    parts = urlsplit(redis_url)
    query = dict(parse_qsl(parts.query))
    query["db"] = "0"
    checkpoint_url = urlunsplit(parts._replace(query=urlencode(query)))
    with from_url(checkpoint_url) as client:
        records = cast(
            "list[dict[bytes, object]]",
            client.module_list(),  # pyright: ignore[reportUnknownMemberType]
        )
        modules = {item[b"name"] for item in records}
        if {b"ReJSON", b"search"} <= modules:
            yield checkpoint_url
            return
    executable = shutil.which("docker")
    if executable is None:
        message = "AI checkpoint tests require Redis JSON/search or Docker."
        raise RuntimeError(message)
    name = f"titancore-ai-tests-{uuid4().hex}"
    # The test owns this disposable container and publishes only to loopback.
    subprocess.run(  # noqa: S603
        [
            executable,
            "run",
            "--detach",
            "--rm",
            "--name",
            name,
            "--publish",
            "127.0.0.1::6379",
            CHECKPOINT_REDIS_IMAGE,
        ],
        check=True,
        capture_output=True,
    )
    try:
        published = subprocess.check_output(  # noqa: S603
            [executable, "port", name, "6379/tcp"], text=True
        ).strip()
        port = published.rsplit(":", 1)[1]
        url = f"redis://127.0.0.1:{port}/0"
        deadline = time.monotonic() + 20
        with from_url(url) as client:
            while True:
                try:
                    client.ping()  # pyright: ignore[reportUnknownMemberType]
                    break
                except RedisConnectionError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.05)
        yield url
    finally:
        # Stop only the container created by this fixture, including failures.
        subprocess.run(  # noqa: S603
            [executable, "stop", name], check=True, capture_output=True
        )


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
