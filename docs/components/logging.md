---
title: Logging
---

The standard bootstrap registers a structured logger. Set `JSON_LOGS=true`
to render JSON through standard logging.

```python
from titanspan.facades import Log

Log.info("document saved", document_id=document_id)
```

Use `debug()`, `info()`, `warning()`, or `error()` in an active
application or execution. Each execution has its own `execution_id`
field. Use `Log.native()` for the native structlog logger. Keep secrets
and raw sensitive AI content out of log fields.
