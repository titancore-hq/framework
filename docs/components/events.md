---
title: Events
---

The standard bootstrap registers an application-scoped event dispatcher.
Define an application event class and an asynchronous listener.

```python
from titanspan.facades import Event

Event.listen(DocumentSaved, record_document)
await Event.dispatch(DocumentSaved(document_id))
```

Call `listen()` in the application context. Dispatch runs within the
current execution. Blinker leaves listener order unspecified and
propagates listener errors. Resolve `EventDispatcher` from the container
and use its `native` property to access the Blinker namespace.
