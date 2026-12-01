---
title: Cache
---

Titanspan provides one application cache repository backed exclusively by
Redis. The repository keeps keys in its configured namespace, serializes JSON
values and bytes, and delegates connection and atomic counter behavior to
redis-py.

Register the cache service provider with an application before startup:

```python
from titanspan import Application
from titanspan.cache import CacheServiceProvider
from titanspan.facades import Cache

application = Application()
application.register(CacheServiceProvider("redis://localhost:6379/0"))

async with application:
    await Cache.put("answer", 42, ttl=60)
    assert await Cache.get("answer") == 42
```

The provider owns the repository lifecycle. Memory and workflow checkpoint
adapters can depend on the `CacheRepository` contract without importing Redis
client types. PostgreSQL remains the only supported database boundary; cache
storage is not a database fallback.
