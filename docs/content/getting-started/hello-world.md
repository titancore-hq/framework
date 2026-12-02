---
title: Hello World
---

The repository includes a minimal FastAPI application composed through
Titancore. It registers a service with the application container and resolves
it in a route.

From the framework repository, install dependencies and start the example:

```sh
uv sync --locked --all-groups
uv run uvicorn --app-dir examples/hello-world app:app --reload
```

Open `http://127.0.0.1:8000/`. The endpoint returns:

```json
{"message":"Hello, Titancore"}
```

The essential composition is:

```python
from titancore import Application
from titancore.container import Provider, Scope, provide
from titancore.foundation.http import FromContainer, inject
from titancore.foundation.http import Kernel


class GreetingService:
    def message(self) -> str:
        return "Hello, Titancore"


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
resolver owns dependency resolution and resource scopes. Titancore pairs the
container lifecycle with the ASGI lifespan and supplies the application root.

For an application directory structure, environment configuration, health route,
container configuration, and tests, see the official
[application skeleton](https://github.com/titancore-hq/titancore).
