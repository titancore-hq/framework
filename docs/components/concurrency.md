---
title: Concurrency
---

Use `Concurrent.run()` to run independent asynchronous operations.
Pass callables, rather than started tasks or coroutine objects.

```python
from titanspan.concurrency import Concurrent

users, documents = await Concurrent.run(fetch_users, fetch_documents)
```

Results follow argument order. AnyIO cancels sibling operations when
one fails and propagates task-group errors. Open a separate application
scope inside each operation that resolves request-scoped services.
Use an AnyIO task group directly for custom coordination.
