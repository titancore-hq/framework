---
title: Application foundation
---

The retained framework foundation composes application paths, settings,
Dishka providers, and a FastAPI host. The application owns the container
lifecycle. Dishka owns dependency resolution and resource finalization.

## Create an application

```python
from titanspan import Application

application = Application(base_path=".")
app = application.asgi
```

`base_path` is expanded and resolved at construction. When omitted, the
current working directory is used. `application.path("storage", "logs")`
joins trusted path segments beneath that base; it does not validate external
input.

## Register services

Use Dishka's provider API through the Titanspan dependency module:

```python
from titanspan import Application
from titanspan.dependencies import Provider, Scope, provide


class GreetingService:
    def message(self) -> str:
        return "Hello"


class AppProvider(Provider):
    @provide(scope=Scope.APP)
    def greeting(self) -> GreetingService:
        return GreetingService()


application = Application(providers=(AppProvider(),))
```

The `providers` argument accepts Dishka providers. Titanspan adds Dishka's
FastAPI integration and pairs the container lifecycle with ASGI startup and
shutdown. Request injection uses Dishka's supported FastAPI integration:

```python
from titanspan.dependencies import FromDishka, inject


@application.asgi.get("/welcome")
@inject
async def welcome(service: FromDishka[GreetingService]) -> dict[str, str]:
    return {"message": service.message()}
```

Routes, request parsing, response handling, and ASGI protocol behavior belong
to FastAPI and Starlette. Titanspan does not provide a parallel routing or
HTTP stack.

## Lifecycle

FastAPI's lifespan starts and closes the application container. An
application can also be managed directly with `async with application`.
Access `application.services` only after startup. Dishka finalizes resources
declared by providers when the application shuts down.

The current foundation does not include application discovery, implicit
global state, a custom service registry, or component auto-registration.
