---
title: Support
---

Use `data_get()` to read nested mappings with a dotted key. The helper
needs no application configuration.

```python
from titanspan.support import data_get

data = {"job": {"state": "ready"}}
state = data_get(data, "job.state", default="unknown")
```

A missing key or an intermediate value other than a mapping returns
the default. An explicit null value at the selected key stays null.
Use ordinary Python mapping operations when the keys are known.
