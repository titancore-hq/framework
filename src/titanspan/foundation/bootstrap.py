"""Compose the standard framework services in one application.

Optional infrastructure stays inactive until its settings select it.
"""

from pathlib import Path

from dishka.provider import BaseProvider
from structlog.stdlib import BoundLogger

from titanspan.agents import AgentProvider
from titanspan.cache.service_provider import CacheProvider
from titanspan.cache.stores_provider import CacheStoresProvider
from titanspan.config.application import ApplicationSettings
from titanspan.database.service_provider import DatabaseProvider
from titanspan.events import EventDispatcher
from titanspan.filesystem import LocalDisk
from titanspan.foundation.application import Application
from titanspan.foundation.service_provider import ServiceProvider
from titanspan.hashing import HashingServiceProvider
from titanspan.http.client import HttpClientProvider
from titanspan.logging import application_logger
from titanspan.validation import ValidationServiceProvider


def bootstrap(
    settings: ApplicationSettings | None = None,
    *,
    base_path: str | Path | None = None,
    providers: tuple[BaseProvider | type[ServiceProvider], ...] = (),
) -> Application:
    """Compose standard providers with optional application additions.

    Args:
        settings: Validated settings. Load from the environment by default.
        base_path: Trusted application root used to select its ``.env`` file.
        providers: Additional application or native providers.

    Returns:
        The composed application before startup.
    """
    root = Path.cwd() if base_path is None else Path(base_path)
    config = (
        settings
        if settings is not None
        else ApplicationSettings.from_environment(env_file=root / ".env")
    )
    redis_url = str(config.cache.url) if config.cache.url is not None else None
    native: list[BaseProvider] = [
        AgentProvider(),
        HashingServiceProvider(),
        ValidationServiceProvider(),
        CacheStoresProvider(
            redis_url, config.cache.memory_size, config.cache.prefix
        ),
        HttpClientProvider(),
    ]
    if config.database.url is not None:
        native.append(DatabaseProvider(config.database.url))
    if redis_url is not None:
        native.append(CacheProvider(redis_url))
    app = Application(
        base_path=root,
        settings=config,
        providers=(*native, *providers),
    )
    app.instance(BoundLogger, application_logger(json_logs=config.json_logs))
    app.singleton(EventDispatcher)
    if config.storage_root is not None:
        app.instance(LocalDisk, LocalDisk(config.storage_root))
    return app
