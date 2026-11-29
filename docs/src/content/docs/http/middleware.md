---
title: "Native HTTP middleware"
---

<span id="native-http-middleware"></span>

Application middleware implements the `HttpMiddleware` contract and is
registered with `Application(http_middleware=...)`. Middleware resolves
through the native container for each request, in the declared outer-to-inner
order. Its registered lifetime determines instance reuse. Its `handle` method
receives the active `HttpRequest` and a typed continuation. It may transform
the request, short-circuit with a response, or modify the downstream response.

```python
from titanspan.contracts.http import (
    HttpMiddleware,
    HttpRequest,
    HttpResponse,
    RequestHandler,
)


class RequestIdMiddleware:
    """Add a request identifier to the final response."""

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Run downstream handling and attach the native request id."""
        result = await next_handler(request)
        result.with_header("X-Request-ID", request.request_id)
        return result
```

Middleware may return `MiddlewareResponse` to support Titanspan, FastAPI, and
Starlette response values. Titanspan preserves backend transmission without
buffering and closes Starlette async-generator streams during cancellation.

`ApplicationBuilder.with_http_middleware()` appends application middleware in
outer-to-inner order. `prepend_http_middleware()` inserts classes before the
application stack while preserving their order; the built-in security header
boundary remains outermost. `insert_http_middleware_before()` and
`insert_http_middleware_after()` place classes around the first matching
registered class. Inserting before `SecurityHeadersMiddleware` raises
`ValueError`; remove or replace that boundary explicitly to change its policy.
`replace_http_middleware()` and `remove_http_middleware()` affect every
matching class. Global declarations retain intentional duplicates. Each built
`Application` receives its own stack snapshot, so later builder changes do not
mutate an existing application.

The canonical `ApplicationBuilder` validates declared request sizes before
endpoint dispatch and adds `SecurityHeadersMiddleware` by default. Streamed
body bytes remain bounded while consumed. The security middleware fills
missing response headers with the secure values from
`ServerConfiguration.security_headers`; an endpoint's explicit header wins.
Set values in `http.server.security_headers` to override or add a header, or
use `null` to remove a default. Call
`remove_http_middleware(SecurityHeadersMiddleware)` when an application has a
deliberate policy at a trusted outer boundary. The defaults omit Content
Security Policy because it depends on application assets, and HSTS because
HTTPS termination and trusted proxy configuration are deployment-specific.

`http.server.trusted_proxies` enables an application-scoped ASGI proxy
adapter. It rewrites client, scheme, host, port, and root-path metadata only
when the direct peer belongs to a configured IP address or network. The
default trusts no peers. `trusted_proxy_headers` limits which forwarded fields
the adapter accepts. Configure `TrustedHostMiddleware` after the proxy adapter
so host validation checks the effective forwarded host.

`MaintenanceModeMiddleware` checks the application configuration and its
persisted runtime state on each request. Configure path patterns in
`maintenance_exceptions` for health and readiness routes. `titanspan down`
can set retry guidance, browser refresh timing, a local redirect, an HTTP
status, or a signed secret bypass cookie. Browser requests can follow the
redirect; JSON requests receive the selected status directly. `titanspan up`
clears runtime options and disables the override. Malformed or unreadable
state remains closed to requests.

The example uses the current native Request implementation's `request_id`
metadata. Application middleware dependencies resolve from the same request
scope used by endpoint injection. The outer pure ASGI middleware keeps the
application, request, and logging contexts active until the final body
message has been sent.

Route middleware may receive immutable string parameters through
`ParameterizedHttpMiddleware`. Use `MiddlewareDeclaration` in route, group,
resource, or controller metadata:

```python
from titanspan.contracts.http import (
    HttpRequest,
    HttpResponse,
    MiddlewareDeclaration,
    RequestHandler,
)
from titanspan.facades import Route


class AccessPolicyMiddleware:
    """Apply one route's declared policy values."""

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Continue requests without route parameters.

        Args:
            request: Active native request.
            next_handler: Remaining middleware and route handler.

        Returns:
            The downstream response.
        """
        return await next_handler(request)

    async def handle_with_parameters(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
        parameters: tuple[str, ...],
    ) -> HttpResponse:
        """Add the selected policy values to the downstream response.

        Args:
            request: Active native request.
            next_handler: Remaining middleware and route handler.
            parameters: Immutable values from the route declaration.

        Returns:
            The downstream response with its policy header.
        """
        response = await next_handler(request)
        return response.with_header("X-Policy", ",".join(parameters))


def staff_documents() -> dict[str, str]:
    """Return one safe marker response for the example route.

    Returns:
        A JSON-compatible status object.
    """
    return {"status": "ok"}


Route.get("/staff", staff_documents).middleware(
    MiddlewareDeclaration(AccessPolicyMiddleware, ("staff", "read")),
)
```

Use the application Router to configure route middleware priority:

```python
application.router.set_middleware_priority(
    AuthenticationMiddleware,
    AccessPolicyMiddleware,
)
application.router.insert_middleware_priority_before(
    AuditMiddleware,
    AccessPolicyMiddleware,
)
```

Priority reorders only configured classes that appear on a route. Middleware
without a priority entry keeps its declared stack position. Parameterized
declarations keep their values and relative order. Priority configuration is
application-local and freezes with route registration at startup.

Conventional `routes/web.py` and `routes/api.py` declarations inherit the
`web` and `api` middleware groups automatically. Every Router starts with
these groups available, and each application may customize their contents.
Their member lists are empty until the application configures middleware;
cookie, session, CSRF, and model-binding middleware remain prerequisites of
their owning components.

Customize a registered group before application startup with
`configure_middleware_group()`. It applies removal and replacement to direct
members, then adds prepended and appended declarations. Use
`insert_middleware_before_in_group()` and
`insert_middleware_after_in_group()` to place one or more declarations around
the first matching direct member. A missing group or insertion reference raises
a native Routing error. Replacing an alias or class inside a parameterized
declaration retains the declaration's parameter values.

Register route aliases and groups through the canonical ApplicationBuilder.
It installs these declarations on each built Application's own Router, so
building multiple Applications does not share mutable routing configuration.

```python
from titanspan.contracts.http import MiddlewareDeclaration
from titanspan.foundation import Application
from titanspan.routing import Router


def configure_staff_group(router: Router) -> None:
    """Customize one route group before application startup.

    Args:
        router: Router owned by the application being built.
    """
    router.configure_middleware_group(
        "staff",
        prepend=(RequestIdMiddleware,),
        remove=(LegacyAuditMiddleware,),
        replace={OldPolicyMiddleware: AccessPolicyMiddleware},
        append=(AuditMiddleware,),
    )

application = (
    Application.builder()
    .with_route_middleware_alias("access", AccessPolicyMiddleware)
    .with_route_middleware_group(
        "staff",
        (MiddlewareDeclaration("access", ("staff", "read")),),
    )
    .configure_route_middleware(configure_staff_group)
    .build()
)
```

`ApplicationBuilder.configure_route_middleware()` runs after aliases and
groups are registered and before application startup. It receives the
Application's own Router, so repeated builds keep configuration isolated.

The middleware class must implement both `HttpMiddleware` and
`ParameterizedHttpMiddleware`. Routing validates this capability during
application startup. The same class may appear with different parameter
tuples. Each distinct declaration runs in registration order. Exact duplicate
declarations run once. `without_middleware` excludes a class or alias across
all parameter tuples. Console `route:list` shows only a parameterized marker.
`RouteCache` stores the parameter count. Neither output includes the values.

Starlette-backed `CorsMiddleware`, `TrustedHostMiddleware`, and
`HttpsRedirectMiddleware` can be registered through the canonical application
builder. The `Middleware` descriptor is Starlette's public configuration
boundary:

```python
from starlette.middleware import Middleware

from titanspan.foundation import Application, ApplicationBuilder
from titanspan.http import CorsMiddleware, TrustedHostMiddleware

application = (
    ApplicationBuilder(Application)
    .with_asgi_middleware(
        Middleware(
            CorsMiddleware,
            allow_origins=["https://client.example.test"],
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
        ),
    )
    .with_asgi_middleware(
        Middleware(
            TrustedHostMiddleware,
            allowed_hosts=["app.example.test", "*.app.example.test"],
        ),
    )
    .build()
)
```

ASGI middleware runs in registration order, outside the native route
middleware. Starlette owns its construction and request behavior. CORS
settings should name the origins, methods, and headers the application uses.
Trusted hosts reject requests with other host values. HTTPS redirection
applies to HTTP and WebSocket scopes.

The HTTP server configuration also enforces request body, multipart file,
field, and part-size limits. The Foundation ASGI boundary assigns and returns
the `X-Request-ID` header. Route-specific middleware registration belongs to
Routing, which owns route groups and dispatch. Application-wide middleware
uses ordinary `HttpMiddleware` declarations without route parameters.

Forwarded client addresses, host names, ports, protocols, and prefixes are
ignored by default. Configure `http.server.trusted_proxies` with the exact
proxy IP addresses or networks before accepting those fields. Do not use the
wildcard unless an outer network boundary blocks untrusted direct access.
Authentication, authorization, sessions, CSRF, and distributed rate limiting
belong to their owning components.
