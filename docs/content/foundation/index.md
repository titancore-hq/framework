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


application = Application()
application.register(AppProvider())
kernel = Kernel(application)
```

The application registers providers before the kernel adds its FastAPI
integration. The kernel bootstraps the application and pairs its container
lifecycle with ASGI startup and shutdown. Request injection uses the supported
FastAPI integration:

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

The HTTP kernel pairs FastAPI's lifespan with the application container. For a
direct application context, call `bootstrap_with(...)` before `async with
application`. Access `application.services` only after startup. Dishka
finalizes resources declared by providers when the application shuts down.

The HTTP kernel supplies the default environment and configuration sequence.
Applications can replace it before the kernel is accessed:

```python
from titanspan import Application
from titanspan.foundation.bootstrap import LoadConfiguration

application = Application()
application.bootstrap_with((LoadConfiguration,))
```

Each bootstrapper creates and binds the repositories it owns through the
application's public container API. Access them with `application["env"]` and
`application["config"]`.

Register Laravel-shaped lifecycle callbacks with `booting`, `booted`, and
`terminating`:

```python
application.booting(lambda app: app.register(AppProvider()))
application.booted(lambda app: app["config"].set("app.ready", True))
application.terminating(lambda app: app["config"].set("app.closed", True))
```

## Logging and exceptions

The default bootstrap sequence creates an application-owned `LogManager` from
`config/logging.yaml`. The configuration follows Laravel's compact channel
shape:

```yaml
default: stack
channels:
  stack:
    driver: stack
    channels: [single, console]
  single:
    driver: single
    path: storage/logs/application.log
  console:
    driver: console
```

Application code can use the facade or resolve the same manager through array
access:

```python
from titanspan.facades import Log

Log.info("job started", {"job": "example"})
application["log"].channel("single").info("written to disk")
```

The shared exception handler reports unexpected HTTP errors through the
configured logger and returns a safe internal-server-error response. HTTP
exceptions keep their status and detail. A future console kernel can reuse the
same handler's reporting and console-rendering methods.

The current foundation does not include application discovery, implicit
global state, a custom service registry, or component auto-registration.
