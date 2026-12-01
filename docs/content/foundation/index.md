---
title: Application foundation
---

The retained framework foundation composes application paths, configuration,
providers, and lifecycle. The separate HTTP kernel owns the FastAPI host. The
application owns the container lifecycle and the resolver owns finalization.

## Create an application

```python
from titanspan import Application
from titanspan.foundation.http import Kernel

application = Application(base_path=".")
kernel = Kernel(application)
app = kernel.asgi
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
from titanspan.foundation.http import Kernel


class GreetingService:
    def message(self) -> str:
        return "Hello"


class AppProvider(Provider):
    @provide(scope=Scope.APP)
    def greeting(self) -> GreetingService:
        return GreetingService()


application = Application(providers=(AppProvider(),))
kernel = Kernel(application)
```

The `providers` argument accepts providers. The HTTP kernel adds the FastAPI
integration and pairs the container lifecycle with ASGI startup and shutdown.
Request injection uses the supported FastAPI integration:

```python
from titanspan.dependencies import FromDishka, inject


@kernel.asgi.get("/welcome")
@inject
async def welcome(service: FromDishka[GreetingService]) -> dict[str, str]:
    return {"message": service.message()}
```

Routes, request parsing, response handling, and ASGI protocol behavior belong
to FastAPI and Starlette. Titanspan does not provide a parallel routing or
HTTP stack.

## Lifecycle

The HTTP kernel pairs FastAPI's lifespan with the application container. An
application can also be managed directly with `async with application`.
Access `application.services` only after startup. Dishka finalizes resources
declared by providers when the application shuts down.

The default environment and configuration sequence is supplied by the
foundation bootstrap package. Applications can replace it before startup:

```python
from titanspan import Application
from titanspan.foundation.bootstrap import LoadConfiguration

application = Application()
application.bootstrap_with((LoadConfiguration,))
```

Each bootstrapper creates and binds the repositories it owns through the
application's public container API. Access them with `application["env"]` and
`application["config"]`.

The current foundation does not include application discovery, implicit
global state, a custom service registry, or component auto-registration.
