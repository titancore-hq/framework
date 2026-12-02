"""Verify real process execution and independent interpreter identities.

Spawned workers import normal Python callables without custom serialization.
"""

import os
from functools import partial
from pathlib import Path

import pytest
from tests.fixtures.parallel_tasks import (
    fail_process,
    overlapping_process,
    process_pipeline,
)

from titancore.parallel.driver import ExecutorDriver

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
WORKERS = 2


async def test_native_processes_overlap(tmp_path: Path) -> None:
    """Require two distinct process interpreters to enter the same barrier.

    Process jobs can compose pure pipelines without parent container state.
    """
    driver = ExecutorDriver("process", workers=WORKERS)
    try:
        callback = partial(overlapping_process, str(tmp_path), WORKERS)
        results = await driver.run([callback, callback])
        assert len(set(results)) == WORKERS
        assert os.getpid() not in results
        assert await driver.run(
            {"pipeline": partial(process_pipeline, 21)}
        ) == {"pipeline": 42}
        with pytest.raises(ValueError, match="process task failed"):
            await driver.run([fail_process])
    finally:
        await driver.close()
