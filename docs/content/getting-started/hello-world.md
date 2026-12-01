---
title: Hello World
---

The repository includes a minimal FastAPI application composed through
Titanspan. It registers a service with the application container and resolves
it in a route.

From the framework repository, install dependencies and start the example:

```sh
uv sync --locked --all-groups
uv run uvicorn --app-dir examples/hello-world app:app --reload
```

Open `http://127.0.0.1:8000/`. The endpoint returns:

```json
{"message":"Hello, Titanspan"}
```

The essential composition is:

```python
from titanspan import Application
from titanspan.container import Provider, Scope, provide
from titanspan.foundation.http import FromContainer, inject
from titanspan.foundation.http import Kernel


class GreetingService:
    def message(self) -> str:
        return "Hello, Titanspan"


class AppProvider(Provider):
    @provide(scope=Scope.APP)
    def greeting(self) -> GreetingService:
        return GreetingService()


application = Application()
application.register(AppProvider())
kernel = Kernel(application)
app = kernel.asgi


@app.get("/")
@inject
async def welcome(
    greeting: FromContainer[GreetingService],
) -> dict[str, str]:
    return {"message": greeting.message()}
```

FastAPI and Starlette own route registration and ASGI behavior. The configured
resolver owns dependency resolution and resource scopes. Titanspan pairs the
container lifecycle with the ASGI lifespan and supplies the application root.

For an application directory structure, environment configuration, health route,
container configuration, and tests, see the official
[application skeleton](https://github.com/titanspan/titanspan).
