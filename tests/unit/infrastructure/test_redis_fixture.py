"""Test Redis endpoint selection for checkpoint integration tests.

Checkpoint tests use a declared Redis service with JSON and search
modules instead of spawning servers or containers from fixtures.
"""

from __future__ import annotations

import socket
from threading import Thread
from urllib.parse import parse_qsl, urlsplit

import pytest
from tests.fixtures import redis as redis_fixture

pytestmark = pytest.mark.unit


def _closed_port_url() -> str:
    """Return a loopback Redis URL on a port nobody is listening on.

    Returns:
        A Redis URL whose connection attempts are refused.
    """
    with socket.socket() as connection:
        connection.bind(("127.0.0.1", 0))
        port = int(connection.getsockname()[1])
    return f"redis://127.0.0.1:{port}/0"


def test_checkpoint_redis_candidates_prefer_configured_url() -> None:
    """Select database zero from the configured Redis URL first.

    Search indexes only database zero, so the candidate URL must
    override the cache database selected by the configured URL.
    """
    candidates = redis_fixture.checkpoint_redis_candidates(
        "redis://localhost:6379/15"
    )

    assert candidates[0].startswith("redis://localhost:6379/15?")
    query = dict(parse_qsl(urlsplit(candidates[0]).query))
    assert query["db"] == "0"


def test_checkpoint_redis_candidates_default_without_configured_url() -> None:
    """Fall back to the conventional local Redis without configuration.

    Candidate probing decides reachability, so no configured URL
    still yields the conventional local server as first candidate.
    """
    candidates = redis_fixture.checkpoint_redis_candidates(None)

    assert candidates[0].startswith("redis://localhost:6379/15?")


def test_checkpoint_redis_candidates_include_declared_service() -> None:
    """Offer the Compose Redis service after any configured server.

    The declared service is the local fallback when the configured
    server does not carry the checkpoint modules.
    """
    candidates = redis_fixture.checkpoint_redis_candidates(
        "redis://localhost:6379/15"
    )

    assert candidates[-1].startswith("redis://127.0.0.1:56379/")
    query = dict(parse_qsl(urlsplit(candidates[-1]).query))
    assert query["db"] == "0"


def test_checkpoint_redis_candidates_deduplicate_service_url() -> None:
    """Avoid probing the declared service twice through one URL.

    Configuring the service endpoint directly must still produce a
    single database-zero candidate for the fixture to probe.
    """
    candidates = redis_fixture.checkpoint_redis_candidates(
        redis_fixture.CHECKPOINT_REDIS_URL
    )

    assert candidates == [f"{redis_fixture.CHECKPOINT_REDIS_URL}?db=0"]


def test_has_checkpoint_modules_rejects_unreachable_server() -> None:
    """Report unreachable candidates so the next source can be tried.

    A refused connection on one candidate must not abort selection
    before the declared service candidate has been probed.
    """
    assert not redis_fixture.has_checkpoint_modules(_closed_port_url())


def test_has_checkpoint_modules_times_out_on_silent_server() -> None:
    """Bound probes against listeners that accept but never respond.

    A non-Redis process holding a candidate port must yield ``False``
    promptly instead of hanging candidate selection indefinitely. The
    probe itself runs in a daemon thread so a boundedness regression
    fails this test instead of hanging the whole suite.
    """
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = int(server.getsockname()[1])

        def hold() -> None:
            """Hold one accepted connection without responding.

            Returns:
                None when the held connection times out or closes.
            """
            connection, _address = server.accept()
            with connection:
                connection.settimeout(30)
                try:
                    while connection.recv(4096):
                        pass
                except OSError:
                    pass

        def probe() -> None:
            """Record the probe result for a silent candidate server.

            Returns:
                None after recording the candidate capability result.
            """
            result.append(
                redis_fixture.has_checkpoint_modules(
                    f"redis://127.0.0.1:{port}/0"
                )
            )

        result: list[bool] = []
        Thread(target=hold, daemon=True).start()
        thread = Thread(target=probe, daemon=True)
        thread.start()
        thread.join(timeout=10)

        assert not thread.is_alive()
        assert result == [False]


def test_has_checkpoint_modules_raises_for_malformed_url() -> None:
    """Fail fast on malformed URLs instead of reporting not capable.

    An explicit configuration typo must stay visible to the operator
    rather than silently falling through to another candidate.
    """
    with pytest.raises(ValueError, match="Redis URL must specify"):
        redis_fixture.has_checkpoint_modules("not-a-redis-url")
