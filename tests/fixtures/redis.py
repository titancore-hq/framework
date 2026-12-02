"""Discover or start an isolated Redis server for integration tests.

An explicit URL takes precedence, while local development needs no exported
environment variable when the Redis executable is available.
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from redis import Redis

if TYPE_CHECKING:
    from types import TracebackType

REDIS_URL_ENV = "TITANCORE_TEST_REDIS_URL"
DEFAULT_REDIS_URL = "redis://localhost:6379/15"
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
    "DEFAULT_REDIS_URL",
    "REDIS_URL_ENV",
    "RedisTestServer",
    "resolve_redis_url",
    "start_local_redis",
]
