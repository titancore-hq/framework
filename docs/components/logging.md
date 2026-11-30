---
title: Logging
---

Foundation provides one lazy logging manager for each application. The
manager resolves named channels through Dishka and closes initialized
destinations during application shutdown.

## Configure channels

Set `logging` in `ApplicationSettings`. Relative file paths resolve beneath
the application root. The default configuration writes console output to
standard error.

```python
from titanspan.foundation import ApplicationSettings, bootstrap

settings = ApplicationSettings(
    logging={
        "default": "application",
        "channels": {
            "application": {
                "driver": "daily",
                "path": "storage/logs/application.log",
                "formatter": "json",
                "level": "INFO",
                "days": 14,
            },
            "errors": {
                "driver": "stderr",
                "formatter": "text",
                "level": "ERROR",
            },
        },
    },
)
application = bootstrap(settings, base_path=".")
```

Set `JSON_LOGS=true` to select JSON output for the default channel when
`logging` is empty. An explicit channel configuration takes precedence.

Each channel accepts a driver, minimum level, formatter, and driver settings.
Built-in drivers include `console`, `stdout`, `stderr`, `single`, `daily`,
`monthly`, `rotating`, `syslog`, `webhook`, `slack`, `memory`, `null`, and
`emergency`. File drivers require `path`; daily, monthly, and rotating
drivers also accept retention settings. The `stack` driver sends records to
its configured child channels in order.

Use `background: true` for a channel whose destination writes block. Its
bounded queue defaults to 1,000 records and drops the newest record when
full. Set `queue_capacity` and `overflow_policy` to select another bound or
overflow behavior. Async logger methods also move blocking writes to an
AnyIO worker.

Webhook and Slack destinations use trusted application configuration. The
webhook driver accepts HTTP or HTTPS URLs and rejects redirects. Do not set
destinations from request data.

## Write structured records

Use `Log` inside an application scope, HTTP request, worker, or workflow.
Keyword values become structured context fields.

```python
from titanspan.facades import Log

Log.info("document saved", document_id=document_id)

with Log.context(job_id=job_id):
    await Log.info_async("processing started")
```

The facade includes `debug`, `info`, `notice`, `warning`, `error`,
`critical`, `alert`, and `emergency` methods. Each has an async counterpart.
Use `Log.channel("errors")` to select a configured channel. Use
`Log.native()` when an integration needs a Structlog `BoundLogger`; it writes
through the same channel, redaction, and delivery path.

Request execution metadata, including `execution_id`, appears in log
context. `Log.context()` restores previous values when its block exits.
`Log.with_context()` adds values to the current execution. Context does not
cross into an independent application scope.

Call `Log.flush_async()` or `Log.close_async()` from async cleanup code.
Application shutdown closes initialized drivers without blocking the event
loop. Logging keeps relative file paths beneath the application root. Use an
absolute path only when deployment configuration requires it.

## Interoperate and test

Use `Log.bridge_standard_logger(name)` to capture one selected Python
standard-library logger. The bridge removes only its own handler on close
and does not change the logger's existing handlers or settings.

Use `Log.fake()` to capture records in a bounded memory driver during a test.

```python
with Log.fake() as captured:
    Log.info("document saved", document_id=42)
    captured.assert_logged(
        "INFO",
        "document saved",
        context={"document_id": 42},
    )
```

The channel redacts common credential fields, including passwords, secrets,
tokens, authorization headers, and cookies, before delivery. Add key
fragments with `sensitive_fields` for application-specific credentials.
Redaction filters structured keys; keep secrets and private AI content out
of messages and other fields.
