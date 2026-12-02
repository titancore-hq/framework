"""Measure construction cost for the retained application foundation.

The benchmark records setup cost without enforcing timing thresholds.
"""

from typing import cast

import pytest
from pytest_benchmark.fixture import BenchmarkFixture

from titancore import Application


@pytest.mark.benchmark
def test_application_construction(benchmark: BenchmarkFixture) -> None:
    """Measure repeated construction of an unstarted application.

    Args:
        benchmark: Pytest Benchmark fixture that records operation timings.
    """
    # The benchmark fixture's callable return type is intentionally broad.
    application = cast("Application", benchmark(Application))

    assert application.base_path.is_absolute()
