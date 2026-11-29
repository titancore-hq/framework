---
title: Workflows and checkpoints
---

Register `CheckpointProvider` from `titanspan.workflows` with a dedicated
Redis URL. It uses the cache provider to compare Redis server identities
at first resolution. Both connections must permit `INFO server`. Different
logical databases on one server fail this check.

Use a standalone checkpoint Redis instance with JSON and search support,
an append-only file on persistent storage, and the `noeviction` policy.
The provider checks server identity. The operator configures persistence
and eviction. The smoke test verifies a graceful container restart. It
does not measure data loss after an abrupt host failure.

Resolve `AsyncRedisSaver` and run its `asetup()` during infrastructure
setup. Pass the native saver and store to `StateGraph.compile()`. Use
the compiled graph for async invocation, streaming, and state transitions.
Resume an interrupt with `Command(resume=value)` and the same thread ID.

Build thread IDs and memory namespaces on the server from the authenticated
user ID. The application must enforce this boundary for every read and
write. Use a user filter when querying documents from a shared table.
