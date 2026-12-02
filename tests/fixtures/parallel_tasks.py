"""Provide picklable process jobs for native executor integration tests.

Every function is importable by a spawned Python worker.
"""

import os
from pathlib import Path
from time import monotonic, sleep

from titancore.pipeline import pipeline


def process_pipeline(value: int) -> int:
    """Compose the pipeline inside a native process.

    Args:
        value: Numeric input bound by the caller.

    Returns:
        Sequentially transformed value.
    """
    return pipeline(value).pipe(lambda current: current * 2).then_return()


def overlapping_process(directory: str, expected: int) -> int:
    """Wait until independent native processes have entered the job.

    Args:
        directory: Temporary test-owned barrier directory.
        expected: Number of workers required at the barrier.

    Returns:
        Native process identifier.
    """
    pid = os.getpid()
    (Path(directory) / str(pid)).write_text("ready")
    deadline = monotonic() + 20
    while len(list(Path(directory).iterdir())) < expected:
        if monotonic() > deadline:
            message = "Native process jobs did not overlap."
            raise TimeoutError(message)
        sleep(0.01)
    return pid


def fail_process() -> int:
    """Raise an ordinary application failure in a spawned worker.

    Raises:
        ValueError: The application failure expected by the test.
    """
    message = "process task failed"
    raise ValueError(message)
