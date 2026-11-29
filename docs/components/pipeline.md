---
title: Pipeline
---

Use a pipeline to apply stages in order. Each stage receives the previous
stage's result. Pipeline instances retain their original stages and input.

```python
from titanspan.pipeline import pipeline

result = pipeline(" item ").through([str.strip, str.upper]).then_return()
```

Use `then_return_async()` for asynchronous stages. Provide an active
execution scope as `container` to resolve class stages with Dishka.
Synchronous resolution supports services that Dishka can resolve
synchronously. Use native LangGraph for stateful workflows.
