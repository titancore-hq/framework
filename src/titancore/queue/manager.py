"""Delegate durable job delivery to Taskiq Redis Streams.

The adapter owns composition while Taskiq owns delivery and acknowledgements.
"""

import asyncio
from collections.abc import Callable
from copy import deepcopy
from functools import partial
from string import hexdigits
from typing import TYPE_CHECKING, cast

from anyio import CancelScope
from taskiq.serializers import JSONSerializer
from taskiq.task import AsyncTaskiqTask

from titancore.config import Repository
from titancore.contracts.concurrency import ConcurrencyManager
from titancore.contracts.container import Container
from titancore.contracts.database import DatabaseSession
from titancore.contracts.queue import QueueManager as QueueManagerContract
from titancore.contracts.queue.job import Job
from titancore.queue._result_backend import ResultBackend
from titancore.queue._retry import RetryMiddleware
from titancore.queue.broker import Broker
from titancore.queue.exceptions import JobFailedError
from titancore.queue.receiver import Receiver
from titancore.queue.result import Result
from titancore.queue.serialization import validate_json

if TYPE_CHECKING:
    from taskiq.decor import AsyncTaskiqDecoratedTask


_NATIVE_JOB_ID_LENGTH = 32
_MAX_BACKOFF = 60.0


class QueueManager(QueueManagerContract):
    """Publish jobs and run bounded native receivers.

    Workers own their application resources. Results expire independently of
    streams; administrators own stream retention and Redis persistence policy.
    """

    def __init__(
        self,
        config: Repository,
        container: Container,
        concurrency: ConcurrencyManager,
        jobs: tuple[type[Job], ...] = (),
    ) -> None:
        """Compose a native broker with application-owned services.

        Args:
            config: Queue URL, namespace and execution limits.
            container: Canonical resolver for registered job classes.
            concurrency: Existing sync and async execution adapter.
            jobs: Explicit application job declarations.
        """
        self._container = container
        self._concurrency = concurrency
        self._workers = config.integer("queue.concurrency", 8)
        self._timeout = config.integer("queue.timeout", 60)
        retention = config.integer("queue.result_ttl", 3600)
        if min(self._workers, self._timeout, retention) <= 0:
            message = "Queue limits and retention must be positive."
            raise ValueError(message)
        url = config.string("queue.url", "redis://localhost:6379/0")
        name = config.string("queue.name", "titancore:queue")
        attempts = config.integer("queue.retries", 3)
        delay = config.float("queue.backoff", 1.0)
        self._drain_timeout = self._timeout + min(
            delay * max(attempts - 1, 0), _MAX_BACKOFF
        )
        self._backend = ResultBackend(
            url,
            result_ex_time=retention,
            prefix_str=name + ":results",
            serializer=JSONSerializer(),
        )
        self._broker = Broker(
            url,
            queue_name=name,
            consumer_group_name=name + ":workers",
            consumer_id="0-0",
            idle_timeout=config.integer(
                "queue.redelivery_ms",
                (int(2 * self._drain_timeout) + 30) * 1000,
            ),
            # A bulk stream read would bypass native receiver admission.
            xread_count=1,
            # Bound the claim lease while a delivery enters prefetch.
            unacknowledged_batch_size=1,
            unacknowledged_lock_timeout=2 * self._drain_timeout,
            xread_block=100,
        )
        self._broker.with_result_backend(self._backend)
        self._broker.with_middlewares(
            RetryMiddleware(
                default_retry_count=attempts,
                default_retry_label=True,
                default_delay=delay,
                max_delay_exponent=_MAX_BACKOFF,
                use_delay_exponent=True,
            )
        )
        self._closed = False
        self._stop: asyncio.Event | None = None
        self._finished = asyncio.Event()
        self._finished.set()
        for job in jobs:
            callback = self._callback(job)
            # Taskiq's decorator erases the callable signature at this boundary.
            self._broker.task(task_name=self._name(job))(callback)

    @staticmethod
    def _name(job: type[Job]) -> str:
        """Use a stable declared class identity as the native task name.

        Args:
            job: Registered application job type.
        """
        return f"{job.__module__}.{job.__qualname__}"

    def _callback(
        self, job: type[Job]
    ) -> Callable[[dict[str, object]], object]:
        """Adapt one registered job to native worker execution.

        Args:
            job: Container-resolved job class.

        Returns:
            Native async job callback.
        """

        async def execute(payload: dict[str, object]) -> object:
            """Run one delivery without exposing application errors.

            Args:
                payload: JSON-safe application data.

            Returns:
                Bounded JSON application result.
            """
            try:
                validate_json(payload)
                async with asyncio.timeout(self._timeout):
                    instance = await self._container.get(job)
                    value = (
                        await self._concurrency.run(
                            [partial(instance.handle, payload)]
                        )
                    )[0]
                validate_json(value)
            except Exception:
                raise JobFailedError from None
            else:
                return value

        return execute

    async def start(self) -> None:
        """Declare native consumer groups and initialize the result backend.

        No worker or scheduler is started implicitly.
        """
        await self._broker.startup()

    async def dispatch(
        self, job: type[Job], payload: dict[str, object]
    ) -> Result:
        """Publish a registered job with JSON data only.

        Args:
            job: Explicitly registered application job type.
            payload: Versioned application data.

        Returns:
            Opaque completion receipt.
        """
        if self._closed:
            message = "Queue manager is closed."
            raise RuntimeError(message)
        validate_json(payload)
        task = cast(
            "AsyncTaskiqDecoratedTask[[dict[str, object]], object] | None",
            self._broker.find_task(self._name(job)),
        )
        if task is None:
            message = "Register the job with QueueServiceProvider first."
            raise ValueError(message)
        receipt = await task.kiq(payload)
        return Result(receipt)

    def result(self, job_id: str) -> Result:
        """Reopen a receipt without submitting another job.

        Args:
            job_id: Opaque identifier returned by dispatch.
        """
        if self._closed:
            message = "Queue manager is closed."
            raise RuntimeError(message)
        if len(job_id) != _NATIVE_JOB_ID_LENGTH or any(
            char not in hexdigits for char in job_id
        ):
            message = "Invalid queue job ID."
            raise ValueError(message)
        return Result(AsyncTaskiqTask(job_id, self._backend))

    def dispatch_after_commit(
        self,
        session: DatabaseSession,
        job: type[Job],
        payload: dict[str, object],
    ) -> None:
        """Publish a job only after the supplied transaction succeeds.

        Args:
            session: Owning database unit of work.
            job: Registered application job class.
            payload: Versioned JSON data copied before deferral.

        Notes:
            This prevents publication on rollback, but is not an atomic
            PostgreSQL-to-Redis outbox. Publication failure remains visible.
        """
        validate_json(payload)
        session.after_commit(partial(self.dispatch, job, deepcopy(payload)))

    async def work(self, stop: asyncio.Event) -> None:
        """Run native bounded receiving until graceful stop is requested.

        Args:
            stop: Application or Console worker shutdown signal.
        """
        if self._closed or self._stop is not None:
            message = "Queue worker is closed or already running."
            raise RuntimeError(message)
        self._stop = stop
        self._finished.clear()
        receiver = Receiver(
            self._broker,
            max_async_tasks=self._workers,
            max_prefetch=self._workers,
            run_startup=False,
            wait_tasks_timeout=self._drain_timeout,
        )
        try:
            await receiver.listen(stop)
        finally:
            try:
                with CancelScope(shield=True):
                    await self._broker.close_listener()
            finally:
                self._stop = None
                self._finished.set()

    async def close(self) -> None:
        """Release broker and result pools owned by this application.

        Running workers must be stopped before application shutdown.
        """
        if not self._closed:
            self._closed = True
            if self._stop is not None:
                self._stop.set()
                await self._finished.wait()
            await self._broker.shutdown()


__all__ = ["QueueManager"]
