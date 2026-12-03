"""Allocate and clean only namespace-owned Redis queue keys.

Shared developer or CI Redis data remains untouched.
"""

from collections.abc import Iterator
from typing import cast
from uuid import uuid4

import pytest
from redis import Redis


@pytest.fixture
def queue_name(redis_url: str) -> Iterator[str]:
    """Yield a queue namespace and remove its keys after execution.

    Args:
        redis_url: Existing disposable Redis service.

    Yields:
        Unique prefix owned exclusively by this test.
    """
    name = "titancore-tests:queue:" + uuid4().hex
    try:
        yield name
    finally:
        # Redis has sync/async command unions at this test-only boundary.
        client = Redis.from_url(redis_url)  # type: ignore
        try:
            keys = cast(
                "Iterator[bytes]",
                client.scan_iter(match=name + "*"),  # type: ignore
            )
            for key in keys:
                client.delete(key)
            client.delete(f"autoclaim:{name}:workers:{name}")
        finally:
            client.close()
