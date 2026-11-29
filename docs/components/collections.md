---
title: Collections
---

Use `collect()` to apply eager, typed transformations to an iterable.
The component needs no application configuration.

```python
from titanspan.collections import collect

numbers = collect([3, 1, 3, 2]).unique().sort().all()
```

Use `filter()`, `reject()`, and `map()` for transformations. Use
`first()` or `count()` to inspect the result. Use `all()` to return a
native list for application code or response serialization.
