"""Compose the FastAPI host and application HTTP lifecycle.

The application remains focused on composition and lifecycle state.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from operator import attrgetter
from typing import TYPE_CHECKING, cast

from dishka.integrations.fastapi import (
    FastapiProvider as _FastapiProvider,
)
from dishka.integrations.fastapi import (
    setup_dishka as _setup_dishka,
)
from fastapi import FastAPI

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable

    from dishka import AsyncContainer

    from titanspan.contracts.foundation.http import ApplicationHost


class Kernel:
    """Own the FastAPI host for one application instance.

    The kernel keeps HTTP-specific implementation details out of Application.
    """

    def __init__(self, application: ApplicationHost) -> None:
        """Create the HTTP host and register its framework provider.

        Args:
            application: Application whose lifecycle owns this host.
        """
        self._application = application
        self._asgi = FastAPI(lifespan=self._lifespan)
        self._configured = False
        # The kernel is the only integration boundary allowed to add its
        # private provider to the application container.
        add_provider = cast(
            "Callable[[object], None]",
            attrgetter("_add_provider")(application),
        )
        add_provider(_FastapiProvider())

    @property
    def asgi(self) -> FastAPI:
        """Return the configured FastAPI host.

        Routes can be registered on the returned ASGI application.
        """
        self.configure()
        return self._asgi

    def configure(self) -> None:
        """Connect the host to the active application services once.

        Configuration is idempotent so repeated application access is safe.
        """
        if self._configured:
            return

        self._application.bootstrap()
        native_container = cast(
            "Callable[[], AsyncContainer]",
            attrgetter("_native_container")(self._application),
        )
        _setup_dishka(native_container(), self._asgi)
        self._configured = True

    @asynccontextmanager
    async def _lifespan(
        self,
        _asgi: FastAPI,
    ) -> AsyncGenerator[None, None]:
        """Pair host lifespan events with application startup and shutdown.

        Args:
            _asgi: FastAPI host that owns this lifespan callback.

        Yields:
            Control to the ASGI host while services are available.
        """
        await self._application.startup()

        try:
            yield
        finally:
            await self._application.shutdown()


__all__ = ["Kernel"]
