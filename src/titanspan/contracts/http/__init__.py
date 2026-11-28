"""Expose shared HTTP service and value contracts.

Callers rely on native contracts, not concrete backend types.
"""

from titanspan.contracts.http.client import (
    HttpClient,
    HttpClientResponse,
    MultipartFile,
    OutgoingRequest,
)
from titanspan.contracts.http.cookies import (
    DEFAULT_COOKIE_OPTIONS,
    CookieOptions,
)
from titanspan.contracts.http.events import ServerSentEvent
from titanspan.contracts.http.middleware import (
    HttpMiddleware,
    MiddlewareDeclaration,
    MiddlewareItem,
    MiddlewareResponse,
    ParameterizedHttpMiddleware,
    RequestHandler,
)
from titanspan.contracts.http.request import HttpRequest
from titanspan.contracts.http.response import (
    AsgiMessage,
    AsgiReceive,
    AsgiResponse,
    AsgiScope,
    AsgiSend,
    HttpResponse,
    ResponseFactory,
)
from titanspan.contracts.http.types import (
    JsonValue,
    QueryParameters,
    QueryParameterValue,
    RequestPayload,
)
from titanspan.contracts.http.uploaded_file import HttpUploadedFile

__all__ = [
    "DEFAULT_COOKIE_OPTIONS",
    "AsgiMessage",
    "AsgiReceive",
    "AsgiResponse",
    "AsgiScope",
    "AsgiSend",
    "CookieOptions",
    "HttpClient",
    "HttpClientResponse",
    "HttpMiddleware",
    "HttpRequest",
    "HttpResponse",
    "HttpUploadedFile",
    "JsonValue",
    "MiddlewareDeclaration",
    "MiddlewareItem",
    "MiddlewareResponse",
    "MultipartFile",
    "OutgoingRequest",
    "ParameterizedHttpMiddleware",
    "QueryParameterValue",
    "QueryParameters",
    "RequestHandler",
    "RequestPayload",
    "ResponseFactory",
    "ServerSentEvent",
]
