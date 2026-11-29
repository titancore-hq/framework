---
title: "HTTP behavioral specification"
---

<span id="http-behavioral-specification"></span>

This specification records the implemented Titanspan HTTP boundary. HTTP
request validation delegates to the Validation component and does not add a
second schema engine. It does not imply capabilities in Authentication,
Filesystem, Concurrency, or Telemetry components.

## Implemented and verified

| Capability | Public boundary | Evidence |
| --- | --- | --- |
| Incoming metadata and typed input | `HttpRequest`, `Request` | `tests/unit/http/test_request.py` |
| Application schema validation of request input | `Validation.validate_request` | `tests/integration/validation/test_validation_application.py` |
| Bounded body and multipart parsing | `ServerConfiguration`, `Request` | Request unit and ASGI tests |
| Query, JSON, and form input trimming and empty-string conversion | `ServerConfiguration`, `Request` | `tests/unit/http/test_request.py`; `tests/integration/http/test_request_lifecycle.py` exercises JSON, urlencoded, multipart, and application overrides |
| Request-owned upload lifecycle | `UploadedFile` | `tests/unit/http/test_uploaded_file.py` |
| Route metadata and request/correlation identifiers | `Request` | Request and dispatch integration tests |
| Native response construction, bodyless status and HEAD semantics | `ResponseFactory`, response classes | `tests/unit/http/test_response.py`, `tests/integration/http/test_asgi_backend.py` |
| Response cookies and removal through injected contract | `HttpResponse`, Foundation adapter | `tests/integration/http/test_contract_capabilities.py`; installed reference app verifies separate secure cookie fields |
| Single and multiple upload access through injected contract | `HttpRequest`, `HttpUploadedFile` | `tests/integration/http/test_contract_capabilities.py` |
| Streaming and SSE response encoding | `StreamResponse`, `ServerSentEvent` | Response unit and ASGI lifecycle tests |
| Ordered dependency-injected middleware | `HttpMiddleware` | `tests/integration/http/test_middleware.py`; installed reference app verifies global request-ID middleware |
| Native middleware responses from FastAPI and Starlette | `MiddlewareResponse`, `AsgiResponse` | `tests/integration/http/test_middleware.py::test_starlette_response_satisfies_native_middleware_contract` and `::test_route_middleware_accepts_starlette_response`; the private adapter preserves backend response transmission without response casts |
| Global middleware stack append, prepend, insert-before, insert-after, replace, and remove | `ApplicationBuilder` | `tests/integration/http/test_middleware.py` exercises real ASGI order and post-build isolation |
| Application-scoped secure response headers with per-header overrides | `SecurityHeadersMiddleware`, `ServerConfiguration` | `tests/integration/http/test_middleware.py` verifies native and streaming responses, route and server errors, redirects, CORS and host short circuits, and native middleware short circuits |
| Declared and streamed oversized request rejection | `RequestSizeLimitMiddleware`, `ServerConfiguration` | `tests/integration/http/test_request_lifecycle.py::test_declared_oversize_is_rejected_before_endpoint_execution` and `::test_chunked_body_limits_stop_before_endpoint_execution` cover parser dispatch; `tests/integration/http/test_asgi_backend.py::test_asgi_receive_wrapper_rejects_oversized_multichunk_bodies` covers native reads |
| Invalid percent-decoded UTF-8 paths rejected before routing | `PathEncodingMiddleware` | `tests/integration/http/test_path_encoding.py`; installed-wheel `scripts/ci/runtime_smoke.py` |
| Trusted proxy allowlists and forwarded metadata validation | `TrustedProxyMiddleware`, `ServerConfiguration` | `tests/integration/http/test_trusted_proxies.py` verifies nearest-untrusted multi-hop selection, duplicate forwarded values, encoded prefixes, public URL generation, and Uvicorn proxy middleware behavior; `tests/unit/http/test_trusted_proxy_parsing.py` |
| Concurrent application isolation for proxy policies | Application-scoped HTTP configuration | `tests/integration/http/test_trusted_proxies.py::test_concurrent_proxy_config_is_application_local` |
| Configured and runtime maintenance state with Console `down` and `up` | `MaintenanceMode`, `MaintenanceState`, `MaintenanceModeMiddleware` | `tests/integration/http/test_maintenance_mode.py`; `tests/integration/console/test_maintenance_commands.py` verifies retry dates, refresh, redirect loop avoidance, status overrides, signed bypass cookies, and `up` restoration; installed-wheel `scripts/ci/runtime_smoke.py` |
| Starlette ASGI middleware through canonical application composition | `ApplicationBuilder.with_asgi_middleware` | `tests/integration/http/test_middleware.py` verifies CORS, host rejection, and HTTPS redirect through native routes |
| Parameter-aware route middleware capability | `ParameterizedHttpMiddleware`, `MiddlewareDeclaration` | `tests/integration/routing/test_parameterized_middleware.py` |
| Canonical builder registration of route middleware aliases and groups | `ApplicationBuilder` | `test_application_builder_registers_isolated_route_groups`; route-discovery integration |
| Built-in `web` and `api` groups on each Router | `Router` and `RouteDiscovery` | `tests/unit/routing/test_groups_and_resources.py`; `test_conventional_route_files_register_web_then_api` |
| Application-wide route middleware configuration callback | `ApplicationBuilder.configure_route_middleware` | `test_conventional_route_files_register_web_then_api` uses a real application Router |
| Route middleware priority ordering and insertion | `Router` | `test_route_middleware_priority_controls_real_dispatch_order`; `test_global_group_route_and_controller_middleware_order`; `tests/unit/routing/test_groups_and_resources.py` |
| Controller middleware action filters | `ControllerMiddleware` | `test_controller_middleware_only_and_except_filter_actions` |
| Ordered group customization and insertion around direct members | `Router` | `test_middleware_group_customization_controls_real_dispatch`; `tests/unit/routing/test_groups_and_resources.py` |
| CORS, trusted hosts, and HTTPS redirects | Native ASGI middleware | `tests/integration/http/test_middleware.py` |
| Sync/async pooled outgoing requests | `HttpClient`, `Http` | Loopback client integration tests |
| Multipart uploads and response cookies | `PendingRequest`, `ClientResponse` | `tests/integration/http/test_client.py` |
| Streaming outgoing response cleanup | `HttpClient.stream_async` | `tests/integration/http/test_client.py` |
| SSE client consumption | `ClientResponse.iter_sse_async` | Loopback and parser tests |
| Context-local fakes and request assertions | `Http.fake`, `Http.assert_sent` | `tests/integration/http/test_http_fakes.py` |
| Bounded async request pools | `Http.pool`, `HttpPoolRequest` | `tests/integration/http/test_http_fakes.py` |
| Outbound URL scheme and credential checks | `PendingRequest`, `HttpClient` | Builder and client integration tests |
| Application-scoped client and request scope | `HttpServiceProvider`, `Application` | HTTP application integration tests |
| URI redirects | `ResponseFactory.redirect`, `Uri.redirect`, named Routing redirects | Routing URI integration tests use the canonical generator and native response factory |

## Middleware parity status

`ApplicationBuilder` can append, prepend, insert, replace, and remove global
middleware classes before building an application. It registers route aliases
and groups and exposes a configuration callback for each built Application's
Router. The built-in `web` and `api` groups are attached automatically to
`routes/web.py` and `routes/api.py`. Those groups are empty until middleware
is configured. Cookie, session, and CSRF middleware remain unavailable.
Database's `bind_model` contract exists, but automatic model-binding
middleware is not integrated into the default groups. Routing owns route
declarations, parameters, exclusions, controller middleware, and
per-application route middleware priority.
Registered route groups support ordered removal, replacement, prepend,
append, and insertion before or after direct members. Priority changes only
configured classes' positions; other declarations keep their positions.

`CorsMiddleware`, `TrustedHostMiddleware`, and `HttpsRedirectMiddleware` wrap
Starlette behavior and can be configured through
`ApplicationBuilder.with_asgi_middleware()`. The native middleware response
contract accepts Titanspan responses and FastAPI or Starlette ASGI responses;
Foundation and Routing adapt those responses through a private backend
boundary without application-owned response casts. Canonical applications reject
declared request sizes above the configured limit before endpoint dispatch,
bound streamed bytes while consumed, and add configurable secure response
headers to native responses, backend short circuits, redirects, streaming
responses, and rendered exception responses. Application-scoped trusted
proxy configuration validates the direct peer before applying selected
forwarded client, host, port, scheme, and prefix values. The client chain is
walked from the direct peer toward the original client and stops at its
nearest untrusted address. Duplicate forwarded fields use the last value
received from the nearest proxy. Safe encoded prefixes remain encoded for
named URL generation; malformed escapes and encoded dot segments are ignored.
When Uvicorn proxy-header processing is enabled, Uvicorn rewrites the client
and scheme before Titanspan middleware runs. Configure only one owner for
overlapping forwarded fields: disable Uvicorn proxy headers when Titanspan
must validate the direct peer, or let Uvicorn own client and scheme handling.
Configured maintenance mode defaults to 503 before route dispatch, with path
exceptions and retry or refresh headers. `titanspan down` atomically persists
retry, refresh, local redirect, status, and optional signed bypass settings
under `storage/framework/maintenance`. Browser redirects avoid redirecting a
request to its current target; JSON requests receive the selected status.
`titanspan up` disables the runtime override. Invalid or unreadable state fails
closed. Pre-rendered maintenance views and shared-cache maintenance state
remain unavailable because Titanspan has no native view renderer and this
middleware does not yet use a distributed maintenance store.
`PathEncodingMiddleware` rejects malformed UTF-8 from the server's
percent-decoded raw path before routing. Parsed request input defaults to
trimming and empty-string conversion through the application-scoped
`ServerConfiguration`; raw request bytes remain unchanged.

Authentication, guest handling, authorization, sessions, encrypted cookies,
CSRF, signed URLs, and rate limiting require their owning application
components and remain outstanding until those integrations exist and pass
behavioral tests.

## Resolution and lifecycle

The application composition root registers one outgoing `HttpClient` behind
the native contract. Its sync and async connection pools are distinct because
the transport implementations have different execution constraints. Both
belong to one application service and close through application shutdown.
The sync pool rejects use from a running async task. Sync-safe configuration
and facade resolution remain synchronous.

The incoming `Request` is created per ASGI call and registered in the native
request scope under both its implementation key and `HttpRequest`. The pure
ASGI context boundary remains active until downstream ASGI execution finishes
sending its complete body. Streaming iterators close before that boundary
exits, including disconnect and cancellation paths. The request then closes
parser-owned resources in a cancellation-shielded finalizer.

The Foundation global middleware stack wraps the HTTP application. Router
middleware wraps only the selected endpoint. This ordering is intentional:
global middleware enters first and exits last. Registering the same middleware
at both levels invokes it twice; neither layer silently deduplicates the other.
Application-wide middleware uses `HttpMiddleware`. Routing may pass immutable
string tuples to `ParameterizedHttpMiddleware`; request values stay on route
declarations and never mutate a shared middleware instance.

## Input and output semantics

Query access is synchronous and preserves duplicate values through
`query_values`. Body parsing is asynchronous and cached. Merged input reads
query values first, then overlays parsed body values. Missing values remain
distinct from explicit null, false, zero, and empty values. Typed accessors
validate and raise native errors without echoing untrusted content.
Request metadata also exposes AJAX and JSON detection, a bounded correlation
identifier, and route name and parameters through the request attributes set
by Routing.

Response fluent header and cookie methods mutate the response and return it.
The native middleware contract exposes cookie creation and removal. Multiple
`Set-Cookie` headers remain separate. JSON values are validated against the
supported JSON model. Statuses 204, 205, and 304, and every `HEAD` response,
transmit no body. A `HEAD` response does not start a stream producer. Redirects reject
protocol-relative and unsupported schemes; external HTTP(S) targets need
explicit permission.

`Uri.redirect()` and named Routing redirects delegate to the application-owned
`ResponseFactory`. Named destinations use the canonical `UriUrlGenerator` and
are relative by default. Redirect validation remains the HTTP component's
responsibility.

## Outgoing request behavior

Request-builder methods return independent immutable builder states. Ordinary
network requests are explicitly synchronous or asynchronous. HTTP error
statuses do not raise automatically. `throw` is opt-in. Retry attempts are
bounded and selected per request; non-idempotent methods require an explicit
idempotency key before retry. Streaming uses an explicit response context
that owns connection release.

Multipart attachments contain replayable immutable bytes. Response cookies
are exposed as immutable values, and the shared client does not retain
upstream cookie state between requests. SSE response iterators parse events
incrementally from streaming byte iterators and cap each in-progress event at
1 MiB of UTF-8 data.

`Http.fake` adapts native fake responses to HTTPX2 mock transports. URL globs
or structured request patterns can repeat one response or consume a response
sequence. Requests are recorded for inspection and assertions. Unmatched
requests raise without a real-network fallback. Fake selection uses a
context-local value and nested scopes restore the previous fake. A fake
created in an Application context can intercept only that Application's
client. A fake created outside an Application context acts as an execution-
wide network guard. Facade and injected-client requests share the active fake.

`Http.pool(max_concurrency=...)` runs named mappings or indexed sequences
through a bounded number of AnyIO workers. Per-request timeouts are supported.
Fail-fast mode cancels pending work and closes responses already received;
collect-errors mode returns exceptions beside successful responses. The
caller owns successful response cleanup.

Outgoing URL checks reject non-HTTP(S) schemes, embedded credentials,
protocol-relative destinations, control characters, and backslashes.
Relative paths require a valid configured base URL at the transport
boundary. Redirect following is disabled by default. When enabled, HTTPX2
follows redirects without a destination allowlist. These checks do not
resolve DNS, restrict private network ranges, or prevent DNS rebinding and
must not be treated as comprehensive SSRF protection.
Applications must not expose unrestricted outgoing requests to AI-generated
or other untrusted destinations until a connection-level policy also covers
DNS resolution, redirects, proxies, and the actual connection destination.
The current HTTP client does not provide that comprehensive policy.

## External integration requirements

- Authentication and authorization require their service providers to expose
  identity and permission context through native request scope.
- Sessions and CSRF protection require a Session owner and state lifecycle.
- Distributed rate limiting requires a Cache-backed policy owner.
- `request.stream()` can feed `StorageDisk.write_stream_async` directly.
  Applications choose trusted destination keys and cleanup ownership; HTTP
  does not provide a storage destination policy.
- OpenTelemetry spans and metrics require the Telemetry component to define
  instrumentation and export lifecycle.
- Trusted proxy behavior must be configured at the ASGI server boundary with
  an explicit proxy allowlist. HTTP does not trust forwarded headers itself.
- Route-specific middleware composition belongs to Routing, which owns route
  groups and dispatch. HTTP reads selected route metadata from request
  attributes.
- Response cookies use validated native `CookieOptions`. Foundation delegates
  cookie mutations to Starlette's response API.
- Windows and multiprocess behavior for application-owned connection pools
  has not been verified.

These boundaries do not block the implemented HTTP behavior above.
