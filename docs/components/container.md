---
title: Service container
---

## Register services

Use `Container()` for standalone services. Use `Application()` for the
same container API with FastAPI.

```python
from titanspan.container import Container


class GreetingService:
    def message(self) -> str:
        return "Hello"


container = Container().singleton(GreetingService)
async with container:
    greeting = await container.make(GreetingService)
```

Use `bind(key, implementation)` for an uncached service.
Use `singleton(key)` for a service shared within the application.
Use `scoped(key)` to share a service within one request or execution.
Each method also accepts a typed factory. Give a factory a return type
when you pass the factory without a separate key.

Use `instance(key, value)` to register an existing value.
Use `alias(source, target)` to resolve the source under another type.
Complete registration before startup. Use `container.native` for the
started Dishka container.

## Application providers

Pass framework provider classes and native Dishka provider instances
in `Application(providers=(...))`. The application calls `register()`,
validates the native graph, and calls `boot()`. Boot can resolve services.
Dishka closes any resources initialized before a startup failure.

```python
from titanspan.facades import App
from titanspan.foundation import Application, ServiceProvider


class GreetingProvider(ServiceProvider):
    def register(self) -> None:
        self.app.scoped(GreetingService)


application = Application(providers=(GreetingProvider,))
async with application, application.scope():
    greeting = await App.make(GreetingService)
```

Use `async with application.scope() as scope` in each background task
or workflow execution. Use `scope.make(Service)` or `App.make(Service)`
within that scope. Application scope is active inside
`async with application`. A request or execution scope belongs to the
task that entered it. Open a separate scope in each concurrent task.

## Inject services in HTTP handlers

```python
from titanspan.container import Inject, inject


@application.asgi.get("/welcome")
@inject
async def welcome(service: Inject[GreetingService]) -> dict[str, str]:
    return {"message": service.message()}
```
