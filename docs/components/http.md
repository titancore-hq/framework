---
title: HTTP
---

Use `bootstrap()` to register the shared HTTP client. An application
that composes its own providers can register `HttpClientProvider()`
from `titanspan.http.client`.

Resolve `Http` in the current scope to send an HTTP request.

```python
from titanspan.facades import App, Http

http = await App.make(Http)
response = await http.get(url)
```

Use `http.client` for the native HTTPX API, or inject `AsyncClient`
directly. FastAPI owns incoming requests, responses, and routing.
