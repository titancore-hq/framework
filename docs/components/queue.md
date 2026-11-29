---
title: Queue
---

Register `QueueProvider` from `titanspan.queue` with the native Redis
broker that declares your tasks. Use a queue server separate from cache
clearing and eviction. Use Taskiq to start a worker. Open the application
container in the worker and pass serializable inputs to tasks. The
locked Taskiq 0.12 release works with Taskiq Redis 1.2.2.
