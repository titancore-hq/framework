"""Compose native work services and pipeline facades through an application.

Thread jobs retain application selection while process jobs remain independent.
"""

from functools import partial

import pytest

from titanspan import Application
from titanspan.concurrency import ConcurrencyManager, ConcurrencyServiceProvider
from titanspan.config import Repository
from titanspan.contracts.concurrency import (
    ConcurrencyManager as ConcurrencyManagerContract,
)
from titanspan.contracts.config import ConfigRepository
from titanspan.contracts.parallel import (
    ParallelManager as ParallelManagerContract,
)
from titanspan.facades import Concurrency, Parallel, Pipeline
from titanspan.parallel import ParallelServiceProvider

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_work_services_and_pipeline_facades() -> None:
    """Run framework jobs through the same container and typed configuration.

    Shutdown closes lazily resolved executors.
    """
    app = Application()
    config = Repository({"parallel": {"driver": "thread", "workers": 2}})
    app.instance(Repository, config)
    app.alias(Repository, ConfigRepository)
    app.register(ConcurrencyServiceProvider())
    app.register(ParallelServiceProvider())
    async with app:
        manager = await Concurrency.manager()
        assert await app.get(ConcurrencyManager) is manager
        assert await app.get(ConcurrencyManagerContract) is manager
        assert await app.get("concurrency") is manager
        parallel = await Parallel.manager()
        assert await app.get(ParallelManagerContract) is parallel
        assert await app.get("parallel") is parallel
        assert await Parallel.driver() is parallel.driver()
        assert await Concurrency.run({"value": partial(pow, 2, 4)}) == {
            "value": 16
        }
        assert await Parallel.run([partial(pow, 2, 4)]) == [16]

        def scoped_pipeline() -> int:
            """Create a pipeline using the application copied to this thread.

            Returns:
                The transformed input value.
            """
            return Pipeline.send(20).pipe(lambda value: value + 1).then_return()

        assert await Parallel.run([scoped_pipeline]) == [21]
    with pytest.raises(RuntimeError, match="closed"):
        parallel.driver()
