---
title: Queues
---

Titancore delegates durable jobs to Taskiq Redis Streams. Register
`ConcurrencyServiceProvider()` and `QueueServiceProvider(MyJob)` in both
producer and worker applications. Job dependencies resolve through the
existing container in the worker's own process.

```python
from titancore.facades import Queue
from titancore.queue import Job


class MyJob(Job):
    async def handle(self, payload: dict[str, object]) -> object:
        return {"processed": payload["id"]}


receipt = await Queue.dispatch(MyJob, {"id": 1})
result = await receipt.wait(seconds=30)
```

Configure `config/queue.yaml` with an application-specific namespace:

```yaml
url: !env [REDIS_URL, "redis://localhost:6379/0"]
name: my-application:queue
concurrency: 8
timeout: 60
retries: 3
backoff: 1.0
result_ttl: 3600
```

Only registered classes execute. Payloads and results must be JSON-compatible,
finite, and at most 64 KiB. No pickle or message-controlled importing is used.
Results retain safe status and bounded values; logs, labels and exception
details are excluded. `JobFailedError` reports terminal failure.

The Console kernel adds `queue:work` when a queue provider is registered.
Run it in an application-owned worker process. Native signal handlers drain
work on SIGINT and SIGTERM, returning the conventional signal exit status.
Code embedding a worker can await `manager.work(stop_event)` instead.
Application shutdown requests worker stop before closing its broker pools.

Taskiq owns retries, backoff, acknowledgements and pending-message recovery.
A delivery-storage failure stops receiving before acknowledgement. A restarted
worker can reclaim the pending job after the native idle and claim lease
periods, even if no new jobs arrive. Duplicate execution remains possible.
Jobs must be idempotent.
`queue.redelivery_ms` controls native pending-entry idle time; keep it above
the longest permitted job duration. Sync work already executing in a thread
cannot be forcibly stopped by an asyncio deadline. CPU-intensive jobs may
inject Parallel; process jobs construct their own resources.

`dispatch_after_commit(session, JobClass, payload)` publishes only after the
PostgreSQL transaction commits. It does not provide atomic database-and-broker
publication; use an application outbox when that guarantee is required.

Worker concurrency and prefetch are bounded. Total backlog size, stream
retention, Redis persistence and memory limits remain deployment policy.
Result retention is finite and separate from stream retention. Redis Stream
recovery depends on the native backend. Newly acquired claim locks expire
after twice the job timeout. An upgrade does not add an expiry to locks
left by an older worker. Do not remove a claim lock while workers run.
Hard-crash behavior under load and production capacity need more verification. This module
provides no exactly-once guarantee, scheduler, distributed batch API or queue
administration dashboard.

Titancore uses Taskiq 0.12 and taskiq-redis 1.2.2. This adapter can claim
pending entries when no new jobs arrive and supports a finite claim lease.
The later adapter skips pending claims when the new-message read is empty.
