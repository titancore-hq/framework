"""Discover or start an isolated Redis server for integration tests.

An explicit URL takes precedence, while local development needs no exported
environment variable when the Redis executable is available. Checkpoint
tests instead use a declared service carrying the JSON and search
modules; fixtures never spawn containers or load server modules.
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from redis import Redis
from redis.exceptions import RedisError

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import TracebackType

REDIS_URL_ENV = "TITANCORE_TEST_REDIS_URL"
DEFAULT_REDIS_URL = "redis://localhost:6379/15"
# The declared Redis service carries the checkpoint modules. Keep this host
# port aligned with the published port in compose.yaml.
CHECKPOINT_REDIS_URL = "redis://127.0.0.1:56379/0"
_STARTUP_TIMEOUT = 5.0


@dataclass
class RedisTestServer:
    """Own one disposable Redis subprocess used by local tests.

    This boundary is documented in the owning module.
    """

    process: subprocess.Popen[bytes]
    url: str

    def close(self) -> None:
        """Terminate the disposable server and wait for its process.

        This boundary is documented in the owning module.
        """
        if self.process.poll() is not None:
            return
        self.process.terminate()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=5)

    def __enter__(self) -> RedisTestServer:
        """Return this server for context-manager use.

        This boundary is documented in the owning module.
        """
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the server when the owning context exits.

        This boundary is documented in the owning module.
        """
        del exc_type, exc, traceback
        self.close()


def resolve_redis_url() -> str | None:
    """Return an explicit or reachable local Redis URL.

    Returns:
        A configured or discovered URL, or ``None`` when Redis is unavailable.
    """
    configured = os.environ.get(REDIS_URL_ENV)
    if configured:
        return configured
    if _can_connect(DEFAULT_REDIS_URL):
        return DEFAULT_REDIS_URL
    return None


def checkpoint_redis_candidates(redis_url: str | None) -> list[str]:
    """Return checkpoint Redis URLs in preference order.

    Args:
        redis_url: Configured Redis URL, or ``None`` to fall back to
            the conventional local cache Redis URL as first candidate.

    Returns:
        The configured server on database zero first, followed by the
        declared Compose Redis service when it differs.
    """
    candidates = [_database_zero_url(redis_url or DEFAULT_REDIS_URL)]
    candidates.append(_database_zero_url(CHECKPOINT_REDIS_URL))
    return list(dict.fromkeys(candidates))


def _database_zero_url(url: str) -> str:
    """Return one Redis URL selecting database zero through its query.

    Args:
        url: Redis URL whose database selection should be overridden.

    Returns:
        The URL with database zero selected.
    """
    # Redis Search indexes only database zero; query DB overrides URLs.
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    query["db"] = "0"
    return urlunsplit(parts._replace(query=urlencode(query)))


def has_checkpoint_modules(url: str) -> bool:
    """Return whether one Redis server offers JSON and search modules.

    Args:
        url: Redis URL to probe without changing its data.

    Returns:
        Whether ReJSON and search are both loaded on the server.

    Raises:
        ValueError: If the URL does not identify a Redis server. An
            explicit configuration typo must fail fast instead of
            silently falling through to another candidate.
    """
    # redis-py combines sync and async return annotations at this boundary.
    from_url = cast(
        "Callable[..., Redis]",
        Redis.from_url,  # pyright: ignore[reportUnknownMemberType]
    )
    # URL query options win over client arguments in redis-py, so the
    # probe removes conflicting options and fixes its own: bounded
    # reads keep silent listeners from hanging candidate selection.
    parts = urlsplit(url)
    options = {
        key: value
        for key, value in parse_qsl(parts.query)
        if key
        not in {"decode_responses", "socket_timeout", "socket_connect_timeout"}
    }
    probe_url = urlunsplit(parts._replace(query=urlencode(options)))
    try:
        with from_url(
            probe_url,
            socket_connect_timeout=1,
            socket_timeout=1,
            decode_responses=False,
        ) as client:
            module_list = cast(
                "Callable[[], list[dict[bytes, object]]]",
                client.module_list,
            )
            records = module_list()
    except RedisError:
        return False
    modules = {item[b"name"] for item in records}
    return {b"ReJSON", b"search"} <= modules


def start_local_redis() -> RedisTestServer | None:
    """Start a disposable local Redis instance when the executable exists.

    Returns:
        The running test server, or ``None`` when Redis cannot be started.
    """
    executable = shutil.which("redis-server")
    if executable is None:
        return None

    port = _free_port()
    # The executable is selected from PATH and receives only fixed arguments.
    process = subprocess.Popen(  # noqa: S603
        [
            executable,
            "--bind",
            "127.0.0.1",
            "--port",
            str(port),
            "--save",
            "",
            "--appendonly",
            "no",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"redis://127.0.0.1:{port}/15"
    deadline = time.monotonic() + _STARTUP_TIMEOUT
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return None
        if _can_connect(url):
            return RedisTestServer(process, url)
        time.sleep(0.05)

    process.terminate()
    process.wait(timeout=5)
    return None


def _can_connect(url: str) -> bool:
    """Probe one Redis URL without changing its data.

    This boundary is documented in the owning module.
    """
    client = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
        url,
        socket_connect_timeout=1,
        socket_timeout=1,
    )
    try:
        client.ping()  # pyright: ignore[reportUnknownMemberType]
    except Exception:
        return False
    finally:
        client.close()
    return True


def _free_port() -> int:
    """Reserve a currently unused TCP port for a disposable server.

    This boundary is documented in the owning module.
    """
    with socket.socket() as connection:
        connection.bind(("127.0.0.1", 0))
        return int(connection.getsockname()[1])


__all__ = [
    "CHECKPOINT_REDIS_URL",
    "DEFAULT_REDIS_URL",
    "REDIS_URL_ENV",
    "RedisTestServer",
    "checkpoint_redis_candidates",
    "has_checkpoint_modules",
    "resolve_redis_url",
    "start_local_redis",
]
