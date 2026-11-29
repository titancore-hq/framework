---
title: Filesystem
---

Set `STORAGE_ROOT` before calling `bootstrap()` to configure a local disk.
Keep the root directory under application control.

```python
from titanspan.facades import Storage

disk = await Storage.disk()
await disk.put("reports/latest.txt", b"report data")
content = await disk.get("reports/latest.txt")
```

Use `exists()` to check for a file and `delete()` to remove it. Pass paths
relative to the root. The disk rejects absolute paths, traversal, and
symlink escapes. Use `disk.native` to access the synchronous fsspec
filesystem with trusted paths.
