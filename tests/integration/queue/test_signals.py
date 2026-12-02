"""Verify native process signal shutdown of queue workers.

Each subprocess constructs its own application and resource pools.
"""

import select
import signal
import subprocess
import sys

import pytest

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM])
def test_worker_signal(
    redis_url: str, number: signal.Signals, queue_name: str
) -> None:
    """Drain a real worker before returning the native signal status.

    Args:
        redis_url: Existing isolated Redis service.
        number: Signal sent only to the owned child process.
        queue_name: Owned test namespace.
    """
    name = queue_name
    process = subprocess.Popen(  # noqa: S603
        [sys.executable, "-m", "tests.fixtures.queue_worker", redis_url, name],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout is not None
        ready, _write, _error = select.select([process.stdout], [], [], 15)
        assert ready, "Worker did not become ready."
        assert process.stdout.readline().strip() == "READY"
        process.send_signal(number)
        _stdout, stderr = process.communicate(timeout=15)
        assert process.returncode == 128 + number, stderr
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=5)
