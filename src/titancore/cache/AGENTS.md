# Cache instructions

Cache support is Redis-only. Keep Redis-py responsible for connections,
commands, expiration, and atomic counters. Keep Titancore responsible for the
namespaced repository API and application-owned lifecycle.

Do not add memory, filesystem, database, or selectable driver backends. Keep
serialization safe and extensible for AI memory and workflow checkpoints.
