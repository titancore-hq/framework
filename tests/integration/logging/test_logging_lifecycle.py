"""Verify application-owned logging across actual FastAPI requests.

The requests share one manager while retaining independent execution context.
"""

from http import HTTPStatus

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from titanspan.facades import Log
from titanspan.foundation import Application, ApplicationSettings
from titanspan.logging import (
    LogCustomizer,
    Logger,
    LoggingServiceProvider,
    MemoryLogDriver,
    MessageLogged,
)

pytestmark = pytest.mark.integration


def test_http_requests_isolate_context_and_close_application_logging() -> None:
    """Bind a unique execution ID to each request and close its log driver.

    The test uses real ASGI requests and a bounded in-memory destination.
    """
    messages: list[MessageLogged] = []

    class CaptureMessages:
        """Observe records from the configured default channel.

        The manager notifies listeners only after record redaction.
        """

        driver: MemoryLogDriver | None = None

        def customize(self, logger: Logger) -> None:
            """Retain the native driver and subscribe before first delivery.

            Args:
                logger: Application-owned default channel logger.
            """
            driver = logger.channel.driver
            assert isinstance(driver, MemoryLogDriver)
            self.driver = driver
            logger.listen(messages.append)

    capture = CaptureMessages()
    customizer: LogCustomizer[Logger] = capture
    settings = ApplicationSettings(
        logging={
            "channels": {
                "default": {
                    "driver": "memory",
                    "tap": ["capture"],
                },
            },
        },
    )
    logging_provider = LoggingServiceProvider(
        customizers={"capture": customizer},
    )
    application = Application(
        settings=settings,
        providers=(logging_provider,),
    )

    @application.asgi.get("/logging-context")
    async def read_logging_context(request: Request) -> dict[str, object]:
        """Write one record and return its current execution metadata.

        Args:
            request: The active FastAPI request.

        Returns:
            The execution-local context visible to the logging facade.
        """
        Log.info("request received", path=request.url.path)
        return Log.get_context()

    with TestClient(application.asgi) as client:
        first = client.get("/logging-context")
        second = client.get("/logging-context")

    assert first.status_code == HTTPStatus.OK
    assert second.status_code == HTTPStatus.OK
    first_id = first.json()["execution_id"]
    second_id = second.json()["execution_id"]
    assert first_id != second_id
    assert [event.record.context["execution_id"] for event in messages] == [
        first_id,
        second_id,
    ]
    assert [event.record.context["path"] for event in messages] == [
        "/logging-context",
        "/logging-context",
    ]
    assert capture.driver is not None
    assert capture.driver.closed
