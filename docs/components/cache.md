---
title: Cache
---

Use `bootstrap()` to configure the cache. Set `CACHE__URL` to a
`redis` or `rediss` URL to use shared Redis storage. Otherwise, the
default cache uses bounded local memory.

```python
from titanspan.facades import Cache

await Cache.put("result", {"count": 3}, ttl=60)
result = await Cache.get("result")
```

Use `await Cache.store("memory")`
for the bounded process-local store. Workers have independent memory
stores. Redis values use JSON serialization. For applications sharing a
Redis database, set a distinct, non-overlapping `CACHE__PREFIX` for each
application, such as `my-application:cache:`. The default stays
`titanspan:cache:`. `Cache.clear()` removes keys under the configured
prefix. Checkpoints and jobs use separate Redis services.

Inject `Redis` for access to the native client when Redis is configured.
The facade uses Cashews for cache operations.
