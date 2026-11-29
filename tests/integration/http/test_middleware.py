"""Exercise native HTTP middleware through a real in-process ASGI server.

The integration uses real components and local test services.
"""

from collections.abc import AsyncIterator
from http import HTTPStatus

import pytest
from fastapi import HTTPException
from fastapi.responses import JSONResponse as FastAPIJSONResponse
from fastapi.testclient import TestClient
from starlette.middleware import Middleware
from starlette.responses import PlainTextResponse, StreamingResponse

from titanspan.contracts.container import ServiceRegistry
from titanspan.contracts.foundation import ServiceProvider
from titanspan.contracts.http import (
    AsgiResponse,
    HttpRequest,
    HttpResponse,
    MiddlewareResponse,
    RequestHandler,
)
from titanspan.foundation import Application, ApplicationBuilder
from titanspan.http import (
    CorsMiddleware,
    HttpsRedirectMiddleware,
    Response,
    SecurityHeadersMiddleware,
    StreamResponse,
    TrustedHostMiddleware,
)
from titanspan.http._middleware_response import adapt_middleware_response

pytestmark = pytest.mark.integration
_PRIVATE_FAILURE_DETAIL = "private failure detail"


class TraceRecorder:
    """Collect middleware order and request metadata for one test app.

    The integration uses real components and local test services.
    """

    def __init__(self) -> None:
        """Initialize an isolated ordered trace.

        The integration uses real components and local test services.
        """
        self.events: list[str] = []

    events: list[str]


class TraceProvider(ServiceProvider):
    """Register the test trace before the application composes its graph.

    The integration uses real components and local test services.
    """

    def __init__(self, trace: TraceRecorder) -> None:
        """Retain the isolated test trace for provider registration.

        The integration uses real components and local test services.
        """
        self._trace = trace

    def register(self, container: ServiceRegistry) -> None:
        """Bind the trace instance before graph composition begins.

        The integration uses real components and local test services.
        """
        container.instance(TraceRecorder, self._trace)

    _trace: TraceRecorder


class FirstMiddleware:
    """Record outer execution and add a header after downstream handling.

    The integration uses real components and local test services.
    """

    def __init__(self, trace: TraceRecorder) -> None:
        """Receive the application-owned trace service.

        The integration uses real components and local test services.
        """
        self._trace = trace

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Wrap the next response while observing the active request.

        The integration uses real components and local test services.
        """
        self._trace.events.append(f"first:{request.path}")
        response = await next_handler(request)
        response.with_header("X-First", "complete")
        return response

    _trace: TraceRecorder


class SecondMiddleware:
    """Record the inner middleware before and after route execution.

    The integration uses real components and local test services.
    """

    def __init__(self, trace: TraceRecorder) -> None:
        """Receive the same application-owned trace service.

        The integration uses real components and local test services.
        """
        self._trace = trace

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Record ordered execution around the downstream route.

        The integration uses real components and local test services.
        """
        self._trace.events.append("second:before")
        response = await next_handler(request)
        self._trace.events.append("second:after")
        return response

    _trace: TraceRecorder


class ThirdMiddleware:
    """Record the outermost position in a builder-configured stack.

    The marker lets the integration test observe bootstrap ordering.
    """

    def __init__(self, trace: TraceRecorder) -> None:
        """Retain this application's trace service.

        Args:
            trace: Application-owned middleware execution trace.
        """
        self._trace = trace

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Record entry before passing control to downstream middleware.

        Args:
            request: Current native request.
            next_handler: Remaining middleware and endpoint handler.

        Returns:
            The downstream response.
        """
        self._trace.events.append(f"third:{request.path}")
        return await next_handler(request)

    _trace: TraceRecorder


class ShortCircuitMiddleware:
    """Return a response before route dispatch to exercise outer policies.

    The middleware models an application-level request rejection.
    """

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Stop dispatch and return a native forbidden response.

        Args:
            request: Current request, intentionally not sent downstream.
            next_handler: Continuation skipped by this short circuit.

        Returns:
            The request rejection response.
        """
        _ = request, next_handler
        return Response("blocked", status=HTTPStatus.FORBIDDEN)


class StarletteResponseMiddleware:
    """Return a backend response through the native middleware contract.

    The canonical outer middleware must still transform the response.
    """

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> PlainTextResponse:
        """Return a Starlette response without invoking route dispatch.

        Args:
            request: Native request that reached this middleware.
            next_handler: Remaining native middleware and route handler.

        Returns:
            A backend response accepted by the native application boundary.
        """
        _ = request, next_handler
        return PlainTextResponse(
            "backend response",
            status_code=HTTPStatus.ACCEPTED,
        )


class FastAPIResponseMiddleware:
    """Return a FastAPI response through the native middleware contract.

    FastAPI response classes remain structurally typed as ASGI responses.
    """

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> MiddlewareResponse:
        """Return a typed FastAPI response without a backend cast.

        Args:
            request: Native request that reached this middleware.
            next_handler: Remaining native middleware and route handler.

        Returns:
            A FastAPI response accepted by the public middleware contract.
        """
        _ = request, next_handler
        response = FastAPIJSONResponse(
            {"message": "fastapi response"},
            status_code=HTTPStatus.ACCEPTED,
        )
        backend_response: MiddlewareResponse = response
        return backend_response


class StarletteStreamingResponseMiddleware:
    """Return a backend-owned stream through native middleware dispatch.

    The test exercises the public response protocol without unsafe casts.
    """

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> MiddlewareResponse:
        """Return a typed ASGI response without casting backend values.

        Args:
            request: Native request that reached this middleware.
            next_handler: Remaining native middleware and route handler.

        Returns:
            A Starlette stream accepted by the public middleware contract.
        """
        _ = request, next_handler

        async def chunks() -> AsyncIterator[str]:
            """Yield response text when the ASGI server sends the body.

            Streaming remains owned by Starlette until response transmission.
            """
            yield "streamed backend response"

        response = StreamingResponse(
            chunks(),
            status_code=HTTPStatus.ACCEPTED,
        )
        backend_response: AsgiResponse = response
        return backend_response


def test_response_adapter_exposes_status_and_rejects_invalid_values() -> None:
    """Keep backend status visible and reject unsupported return values.

    The adapter accepts only native or ASGI response contracts.
    """
    backend_response = PlainTextResponse(
        "backend response",
        status_code=HTTPStatus.ACCEPTED,
    )

    adapted = adapt_middleware_response(backend_response)

    assert adapted.status_code == HTTPStatus.ACCEPTED
    with pytest.raises(TypeError, match="Middleware responses must be"):
        adapt_middleware_response(object())


def test_native_middleware_is_ordered_injected_and_can_transform_response() -> (
    None
):
    """Inject middleware from the native container around a real route.

    The integration uses real components and local test services.
    """
    trace = TraceRecorder()
    application = Application(
        config={"app": {"name": "middleware test"}},
        service_providers=(TraceProvider(trace),),
        http_middleware=(FirstMiddleware, SecondMiddleware),
    )

    async def endpoint() -> Response:
        """Return one native response through the ASGI test client.

        The integration uses real components and local test services.
        """
        return Response("ok")

    application.asgi.add_api_route("/middleware", endpoint)

    with TestClient(application.asgi) as client:
        result = client.get("/middleware")

    assert result.status_code == HTTPStatus.OK
    assert result.text == "ok"
    assert result.headers["x-first"] == "complete"
    assert trace.events == [
        "first:/middleware",
        "second:before",
        "second:after",
    ]


def test_starlette_response_satisfies_native_middleware_contract() -> None:
    """Adapt a Starlette response and retain outer secure headers.

    The backend object passes through real builder and ASGI middleware.
    """
    application = (
        ApplicationBuilder(Application)
        .with_http_middleware(StarletteResponseMiddleware)
        .build()
    )

    with TestClient(application.asgi) as client:
        result = client.get("/backend-response")

    assert result.status_code == HTTPStatus.ACCEPTED
    assert result.text == "backend response"
    assert result.headers["x-content-type-options"] == "nosniff"


def test_fastapi_response_satisfies_native_middleware_contract() -> None:
    """Dispatch FastAPI responses through native middleware without casts.

    The application applies its configured security headers before sending.
    """
    application = (
        ApplicationBuilder(Application)
        .with_http_middleware(FastAPIResponseMiddleware)
        .build()
    )

    with TestClient(application.asgi) as client:
        result = client.get("/fastapi-response")

    assert result.status_code == HTTPStatus.ACCEPTED
    assert result.json() == {"message": "fastapi response"}
    assert result.headers["x-content-type-options"] == "nosniff"


def test_starlette_streaming_response_adapts_without_casts() -> None:
    """Keep streaming responses inside the typed native middleware API.

    Native security middleware must still modify headers before transmission.
    """
    application = (
        ApplicationBuilder(Application)
        .with_http_middleware(StarletteStreamingResponseMiddleware)
        .build()
    )

    with TestClient(application.asgi) as client:
        result = client.get("/streamed-backend-response")

    assert result.status_code == HTTPStatus.ACCEPTED
    assert result.text == "streamed backend response"
    assert result.headers["x-content-type-options"] == "nosniff"


def test_route_middleware_accepts_starlette_response() -> None:
    """Normalize a Starlette response through route middleware dispatch.

    Foundation's global middleware still applies its response policy.
    """
    application = (
        ApplicationBuilder(Application)
        .with_route_middleware_alias(
            "backend-response",
            StarletteResponseMiddleware,
        )
        .build()
    )

    async def endpoint() -> dict[str, str]:
        """Return a receipt if route middleware allows endpoint dispatch.

        The response middleware short-circuits this route.
        """
        return {"status": "dispatched"}

    application.router.get("/route-backend-response", endpoint).middleware(
        "backend-response",
    )

    with TestClient(application.asgi) as client:
        result = client.get("/route-backend-response")

    assert result.status_code == HTTPStatus.ACCEPTED
    assert result.text == "backend response"
    assert result.headers["x-content-type-options"] == "nosniff"


def test_route_middleware_returns_native_short_circuit_response() -> None:
    """Return native responses through route middleware without adaptation.

    The endpoint remains uncalled when middleware short-circuits dispatch.
    """
    application = (
        ApplicationBuilder(Application)
        .with_route_middleware_alias("native-block", ShortCircuitMiddleware)
        .build()
    )
    handled: list[bool] = []

    async def endpoint() -> dict[str, str]:
        """Record endpoint execution if route middleware allows dispatch.

        The short-circuit response should prevent this function from running.
        """
        handled.append(True)
        return {"status": "dispatched"}

    application.router.get("/route-native-response", endpoint).middleware(
        "native-block",
    )

    with TestClient(application.asgi) as client:
        result = client.get("/route-native-response")

    assert result.status_code == HTTPStatus.FORBIDDEN
    assert result.text == "blocked"
    assert result.headers["x-content-type-options"] == "nosniff"
    assert handled == []


def test_application_builder_configures_an_isolated_global_stack() -> None:
    """Apply middleware stack edits before each application is built.

    Existing applications retain their immutable stack after builder edits.
    """
    trace = TraceRecorder()
    builder = Application.builder().with_service_provider(
        TraceProvider(trace),
    )
    builder.with_http_middleware(FirstMiddleware, SecondMiddleware)
    builder.prepend_http_middleware(ThirdMiddleware)
    builder.replace_http_middleware(FirstMiddleware, SecondMiddleware)
    first_application = builder.build()
    builder.remove_http_middleware(SecondMiddleware)
    second_application = builder.build()

    async def endpoint() -> Response:
        """Return a native response through either built application.

        Returns:
            A short response proving the selected middleware stack ran.
        """
        return Response("ok")

    first_application.asgi.add_api_route("/first", endpoint)
    second_application.asgi.add_api_route("/second", endpoint)
    with TestClient(first_application.asgi) as client:
        assert client.get("/first").text == "ok"
    assert trace.events == [
        "third:/first",
        "second:before",
        "second:before",
        "second:after",
        "second:after",
    ]
    trace.events.clear()
    with TestClient(second_application.asgi) as client:
        assert client.get("/second").text == "ok"
    assert trace.events == ["third:/second"]


def test_application_builder_inserts_global_middleware_around_reference() -> (
    None
):
    """Insert middleware before and after one registered global class.

    Real requests observe declared order and preserve intentional duplicates.
    """
    with pytest.raises(ValueError, match="reference"):
        Application.builder().insert_http_middleware_before(
            FirstMiddleware,
            ThirdMiddleware,
        )

    trace = TraceRecorder()
    application = (
        Application.builder()
        .with_service_provider(TraceProvider(trace))
        .with_http_middleware(FirstMiddleware, SecondMiddleware)
        .insert_http_middleware_before(
            SecondMiddleware,
            ThirdMiddleware,
        )
        .insert_http_middleware_after(
            FirstMiddleware,
            ThirdMiddleware,
        )
        .build()
    )
    application.asgi.add_api_route("/inserted", lambda: {"ok": True})

    with TestClient(application.asgi) as client:
        response = client.get("/inserted")

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"ok": True}
    assert trace.events == [
        "first:/inserted",
        "third:/inserted",
        "third:/inserted",
        "second:before",
        "second:after",
    ]


def test_security_headers_wrap_prepended_short_circuiting_middleware() -> None:
    """Keep the default security layer outside custom short circuits.

    Application middleware cannot silently bypass the response safeguards.
    """
    with pytest.raises(ValueError, match="outermost"):
        Application.builder().insert_http_middleware_before(
            SecurityHeadersMiddleware,
            ShortCircuitMiddleware,
        )

    application = (
        Application.builder()
        .prepend_http_middleware(ShortCircuitMiddleware)
        .build()
    )
    with TestClient(application.asgi) as client:
        result = client.get("/short-circuit")

    assert result.status_code == HTTPStatus.FORBIDDEN
    assert result.text == "blocked"
    assert result.headers["x-content-type-options"] == "nosniff"


def test_cors_and_trusted_host_middleware_use_starlette_policy() -> None:
    """Handle CORS preflight and reject untrusted Host values.

    These ASGI middleware adapters delegate protocol behavior to Starlette.
    """
    application = (
        ApplicationBuilder(Application)
        .with_asgi_middleware(
            Middleware(
                CorsMiddleware,
                allow_origins=["https://client.test"],
                allow_methods=["GET"],
            ),
        )
        .with_asgi_middleware(
            Middleware(
                TrustedHostMiddleware,
                allowed_hosts=["testserver"],
            ),
        )
        .build()
    )

    async def endpoint() -> Response:
        """Return a response for security middleware integration checks.

        The test only inspects behavior added by the outer middleware.
        """
        return Response("ok")

    application.router.get("/security", endpoint)
    with TestClient(application.asgi) as client:
        preflight = client.options(
            "/security",
            headers={
                "Origin": "https://client.test",
                "Access-Control-Request-Method": "GET",
            },
        )
        rejected = client.get(
            "/security",
            headers={"Host": "untrusted.test"},
        )

    assert preflight.status_code == HTTPStatus.OK
    assert preflight.headers["access-control-allow-origin"] == (
        "https://client.test"
    )
    assert preflight.headers["x-content-type-options"] == "nosniff"
    assert rejected.status_code == HTTPStatus.BAD_REQUEST
    assert rejected.headers["x-content-type-options"] == "nosniff"


def test_https_redirect_middleware_uses_secure_scheme() -> None:
    """Redirect plain HTTP before dispatching the application route.

    The ASGI route remains reachable after the client uses HTTPS.
    """
    application = (
        ApplicationBuilder(Application)
        .with_asgi_middleware(Middleware(HttpsRedirectMiddleware))
        .build()
    )

    async def endpoint() -> Response:
        """Return a response that should not run over plain HTTP.

        The middleware redirects before this endpoint can execute.
        """
        return Response("secure")

    application.router.get("/secure", endpoint)
    with TestClient(application.asgi) as client:
        result = client.get("/secure", follow_redirects=False)

    assert result.status_code == HTTPStatus.TEMPORARY_REDIRECT
    assert result.headers["location"] == "https://testserver/secure"
    assert result.headers["x-content-type-options"] == "nosniff"


def test_security_headers_cover_route_errors_and_server_errors() -> None:
    """Apply configured headers to rendered client and server errors.

    Both FastAPI exception responses and the generic server response use the
    same application security policy.
    """
    application = ApplicationBuilder(Application).build()

    async def client_error() -> None:
        """Raise an expected HTTP exception for the native error handler.

        The configured response must retain its original 404 status.
        """
        raise HTTPException(status_code=HTTPStatus.NOT_FOUND)

    async def server_error() -> None:
        """Raise an unexpected error rendered by Foundation.

        The response must not expose this private error detail.
        """
        raise RuntimeError(_PRIVATE_FAILURE_DETAIL)

    application.router.get("/missing", client_error)
    application.router.get("/failure", server_error)
    with TestClient(
        application.asgi,
        raise_server_exceptions=False,
    ) as client:
        missing = client.get("/missing")
        failure = client.get("/failure")

    assert missing.status_code == HTTPStatus.NOT_FOUND
    assert missing.headers["x-content-type-options"] == "nosniff"
    assert failure.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert failure.headers["x-content-type-options"] == "nosniff"
    assert _PRIVATE_FAILURE_DETAIL not in failure.text


def test_builder_applies_secure_headers_with_application_overrides() -> None:
    """Apply safe defaults and preserve an application's explicit values.

    Each application receives the response policy parsed from its own config.
    """
    default_application = Application.builder().build()
    custom_application = (
        Application.builder()
        .with_config(
            {
                "http": {
                    "server": {
                        "security_headers": {
                            "X-Frame-Options": "SAMEORIGIN",
                            "X-Content-Type-Options": None,
                            "X-Application-Header": "enabled",
                        }
                    }
                }
            }
        )
        .build()
    )
    disabled_application = (
        Application.builder()
        .remove_http_middleware(SecurityHeadersMiddleware)
        .build()
    )

    def default_endpoint() -> Response:
        """Return a response that uses all configured defaults.

        The outer middleware applies its application policy after dispatch.
        """
        return Response("default")

    def custom_endpoint() -> Response:
        """Keep route-specific values while using application defaults.

        The policy does not overwrite an explicit response header.
        """
        return Response(
            "custom",
            headers={"Referrer-Policy": "no-referrer"},
        )

    async def stream_endpoint() -> StreamResponse:
        """Return a streamed body without consuming its iterator.

        The middleware must finish headers before stream transmission.
        """

        async def chunks() -> AsyncIterator[str]:
            """Yield one response chunk while preserving backpressure.

            The response adapter owns iterator cleanup.
            """
            yield "streamed"

        return StreamResponse(chunks())

    default_application.router.get("/headers", default_endpoint)
    custom_application.router.get("/headers", custom_endpoint)
    custom_application.router.get("/stream", stream_endpoint)
    disabled_application.router.get("/headers", default_endpoint)

    with TestClient(default_application.asgi) as client:
        default = client.get("/headers")
    with TestClient(custom_application.asgi) as client:
        custom = client.get("/headers")
        streamed = client.get("/stream")
    with TestClient(disabled_application.asgi) as client:
        disabled = client.get("/headers")

    assert default.headers["x-content-type-options"] == "nosniff"
    assert default.headers["x-frame-options"] == "DENY"
    assert default.headers["referrer-policy"] == (
        "strict-origin-when-cross-origin"
    )
    assert default.headers["x-permitted-cross-domain-policies"] == "none"
    assert default.headers["x-xss-protection"] == "0"
    assert custom.headers["x-frame-options"] == "SAMEORIGIN"
    assert "x-content-type-options" not in custom.headers
    assert custom.headers["x-application-header"] == "enabled"
    assert custom.headers["referrer-policy"] == "no-referrer"
    assert streamed.text == "streamed"
    assert streamed.headers["x-frame-options"] == "SAMEORIGIN"
    assert "x-frame-options" not in disabled.headers
