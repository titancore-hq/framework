"""Verify behavior in native value contracts used by framework components.

These tests cover validation, encoding, and immutable execution metadata.
"""

from datetime import UTC, datetime

import pytest

from titanspan._application_context import (
    ApplicationContextError,
    active_application_context,
    bind_application_context,
)
from titanspan.contracts.http import (
    HttpRequest,
    MiddlewareDeclaration,
    MiddlewareResponse,
    MultipartFile,
    RequestHandler,
    ServerSentEvent,
)
from titanspan.contracts.queue import JobContext
from titanspan.foundation import Application

pytestmark = pytest.mark.unit


class PassThroughMiddleware:
    """Provide a valid middleware class target for route declarations.

    The implementation delegates to the next configured handler.
    """

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> MiddlewareResponse:
        """Delegate the request without changing its response.

        Args:
            request: Request received from the preceding middleware.
            next_handler: Configured continuation for this request.

        Returns:
            The response created by the next handler.
        """
        return await next_handler(request)


def _multipart_file_from_mutable_input() -> MultipartFile:
    """Construct a file from a mutable object to verify runtime validation.

    Deserialized request values can violate the annotated public type.
    """
    content = bytearray(b"data")
    # This input models untrusted data crossing the annotated boundary.
    return MultipartFile(
        filename="report.txt",
        content=content,  # pyright: ignore[reportArgumentType]
    )


def test_multipart_file_accepts_valid_immutable_content() -> None:
    """Retain safe filename and media metadata with immutable bytes.

    Semicolon parameters in a media type remain supported.
    """
    attachment = MultipartFile(
        filename="report.txt",
        content=b"report",
        content_type="text/plain; charset=utf-8",
    )

    assert attachment.filename == "report.txt"
    assert attachment.content == b"report"


def test_multipart_file_rejects_unsafe_filenames() -> None:
    """Reject empty filenames and control characters.

    This prevents multipart metadata from injecting header content.
    """
    for filename in ("", "bad\nname", "bad\x7fname"):
        with pytest.raises(ValueError, match="filenames must be printable"):
            MultipartFile(filename=filename, content=b"data")


def test_multipart_file_rejects_invalid_content_types() -> None:
    """Reject malformed media types and line controls.

    Content types are sent as multipart headers.
    """
    for content_type in ("textplain", "text/plain\r"):
        with pytest.raises(ValueError, match="content types must be valid"):
            MultipartFile(
                filename="report.txt",
                content=b"data",
                content_type=content_type,
            )


def test_multipart_file_rejects_mutable_attachment_content() -> None:
    """Require immutable bytes so a request remains replayable.

    Mutable buffers could change after request construction.
    """
    with pytest.raises(TypeError, match="content must be bytes"):
        _multipart_file_from_mutable_input()


def test_server_sent_event_encodes_multiline_metadata_and_data() -> None:
    """Encode each metadata and data line using the SSE field grammar.

    Structured data is serialized as compact JSON.
    """
    event = ServerSentEvent(
        data={"ready": True},
        event="update\ncomplete",
        identifier="event-1",
        retry=0,
    )

    assert event.encode() == (
        b"event: update\nevent: complete\n"
        b'id: event-1\nretry: 0\ndata: {"ready":true}\n\n'
    )


def test_server_sent_event_encodes_empty_string_data() -> None:
    """Encode empty string data as the required empty data field.

    Events without optional metadata still end with a blank line.
    """
    assert ServerSentEvent(data="").encode() == b"data: \n\n"


def test_server_sent_event_rejects_invalid_metadata() -> None:
    """Reject metadata that can break the SSE event structure.

    Invalid values fail when encoded, before bytes reach a response stream.
    """
    invalid_values = [
        ("bad\rvalue", None, None, "carriage returns"),
        (None, "bad\x00identifier", None, "must not contain NUL"),
        (None, "bad\ridentifier", None, "carriage returns"),
        (None, None, -1, "must be non-negative"),
    ]
    for event, identifier, retry, message in invalid_values:
        with pytest.raises(ValueError, match=message):
            ServerSentEvent(
                data="payload",
                event=event,
                identifier=identifier,
                retry=retry,
            ).encode()


def test_middleware_declaration_accepts_aliases_and_classes() -> None:
    """Freeze parameters for either a named or typed middleware target.

    The class form preserves the native middleware protocol.
    """
    alias = MiddlewareDeclaration("auth", ("required",))
    typed = MiddlewareDeclaration(PassThroughMiddleware)

    assert alias.parameters == ("required",)
    assert typed.target is PassThroughMiddleware


def test_middleware_declaration_rejects_empty_values() -> None:
    """Reject empty aliases and route parameters.

    Invalid declarations cannot silently resolve to a default middleware.
    """
    invalid_values = [
        ("   ", (), "aliases must not be empty"),
        ("auth", ("",), "parameters must be non-empty strings"),
    ]
    for target, parameters, message in invalid_values:
        with pytest.raises(ValueError, match=message):
            MiddlewareDeclaration(target, parameters)


def test_job_context_freezes_caller_metadata() -> None:
    """Copy and freeze per-attempt metadata before exposing it to a job.

    Caller mutations after construction cannot change the active context.
    """
    metadata: dict[str, str | int | float | bool] = {"source": "api"}
    context = JobContext(
        job_id="job-1",
        job_name="process-document",
        connection="queue",
        queue="default",
        attempt=1,
        max_attempts=3,
        dispatched_at=datetime.now(UTC),
        metadata=metadata,
    )
    metadata["source"] = "changed"

    frozen = context.metadata
    assert frozen == {"source": "api"}
    assert frozen is not None
    with pytest.raises(TypeError):
        # Attempt mutation to verify the public mapping is immutable.
        frozen["source"] = "changed"  # pyright: ignore[reportIndexIssue]


def test_job_context_allows_missing_optional_metadata() -> None:
    """Represent jobs without custom metadata as an absent mapping.

    Attempt fields remain available independently of optional metadata.
    """
    context = JobContext(
        job_id="job-1",
        job_name="process-document",
        connection="queue",
        queue="default",
        attempt=1,
        max_attempts=1,
        dispatched_at=datetime.now(UTC),
    )

    assert context.metadata is None


@pytest.mark.anyio
async def test_application_context_rejects_a_foreign_container() -> None:
    """Keep an active binding intact when a foreign Container is supplied.

    The execution scope can only be paired with its owning application.
    """
    application = Application()
    foreign_application = Application()

    async with application:
        current = active_application_context()
        assert current is not None
        with (
            pytest.raises(ApplicationContextError, match="must belong"),
            bind_application_context(
                application,
                foreign_application,
                current.scope,
            ),
        ):
            pytest.fail("A foreign Container must not bind the scope.")
