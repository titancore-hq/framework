"""Verify framework provider registration merges with application providers.

The default bootstrap sequence registers framework providers atomically,
while ``with_providers`` registers application providers through the same
canonical container boundary.
"""

from pathlib import Path
from typing import cast

import pytest
from tests.fixtures.auth_user_provider import AuthUserProvider

from titancore import Application
from titancore.config import Repository
from titancore.container import Provider, Scope, provide
from titancore.contracts.ai import AIManager as AIManagerContract
from titancore.contracts.auth import Guard as GuardContract
from titancore.contracts.auth.user_provider import UserProvider
from titancore.contracts.cache import CacheRepository
from titancore.contracts.concurrency import (
    ConcurrencyManager as ConcurrencyManagerContract,
)
from titancore.contracts.database import Database as DatabaseContract
from titancore.contracts.events import Dispatcher as DispatcherContract
from titancore.contracts.hashing import HashManager as HashManagerContract
from titancore.contracts.parallel import (
    ParallelManager as ParallelManagerContract,
)
from titancore.contracts.queue import QueueManager as QueueManagerContract
from titancore.contracts.validation import Factory as ValidationFactoryContract
from titancore.foundation import ApplicationLifecycleError
from titancore.foundation.bootstrap import (
    RegisterProviders,
    default_bootstrappers,
)
from titancore.foundation.providers import PROVIDERS
from titancore.queue import QueueManager

pytestmark = pytest.mark.unit


class GreetingService:
    """Return one deterministic greeting for provider resolution checks.

    The service has no dependencies beyond its own message.
    """

    def message(self) -> str:
        """Return the greeting owned by this service.

        Returns:
            The fixed greeting used by the resolution assertions.
        """
        return "hello from the application provider"


class GreetingServiceProvider(Provider):
    """Provide the greeting service exactly like an application provider.

    Like framework providers, the constructor takes no dependencies.
    """

    def __init__(self) -> None:
        """Initialize the provider declarations.

        The greeting factory is declared on the provider base class.
        """
        super().__init__()

    @provide(scope=Scope.APP)
    def provide_greeting(self) -> GreetingService:
        """Create the application-scoped greeting service.

        Returns:
            The greeting service resolved through the container.
        """
        return GreetingService()


def test_default_bootstrappers_include_provider_registration() -> None:
    """Place provider registration after configuration in the defaults.

    Framework providers read configuration when their services resolve, so
    registration must run after the configuration bootstrapper.
    """
    bootstrappers = default_bootstrappers()

    assert bootstrappers[-1] is RegisterProviders


def test_framework_provider_classes_take_no_constructor_arguments() -> None:
    """Construct every default provider class without any arguments.

    Providers are pure declarations: factories receive their services
    as injected parameters from the container graph.
    """
    for provider_type in PROVIDERS:
        assert isinstance(provider_type(), Provider)


def test_default_bootstrap_registers_framework_providers(
    tmp_path: Path,
) -> None:
    """Bind the framework services that need no application account provider.

    Args:
        tmp_path: Isolated application root with no configuration files.
    """
    application = Application(base_path=tmp_path)
    application.bootstrap_with(default_bootstrappers())

    assert application.bound(ConcurrencyManagerContract)
    assert application.bound(ValidationFactoryContract)
    assert application.bound(HashManagerContract)
    assert application.bound(QueueManagerContract)
    assert application.bound(CacheRepository)
    assert application.bound(ParallelManagerContract)
    assert application.bound(DispatcherContract)
    assert application.bound(AIManagerContract)
    assert application.bound(DatabaseContract)


def test_default_bootstrap_skips_auth_without_a_user_provider(
    tmp_path: Path,
) -> None:
    """Leave guard services unbound until an account provider is supplied.

    The auth graph depends on an application-owned ``UserProvider``; without
    one the remaining framework providers still register.

    Args:
        tmp_path: Isolated application root with no configuration files.
    """
    application = Application(base_path=tmp_path)
    application.bootstrap_with(default_bootstrappers())

    assert application.bound(ConcurrencyManagerContract)
    assert not application.bound(GuardContract)


def test_default_bootstrap_registers_auth_with_a_user_provider(
    tmp_path: Path,
) -> None:
    """Bind guard services when the application supplies account retrieval.

    Args:
        tmp_path: Isolated application root with no configuration files.
    """
    application = Application(base_path=tmp_path)
    application.instance(UserProvider, AuthUserProvider([]))
    application.bootstrap_with(default_bootstrappers())

    assert application.bound(GuardContract)


@pytest.mark.anyio
async def test_with_providers_accepts_provider_classes(
    tmp_path: Path,
) -> None:
    """Instantiate an application provider class with the application.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    application = Application(base_path=tmp_path)
    assert application.with_providers(GreetingServiceProvider) is application
    application.bootstrap_with(default_bootstrappers())

    async with application:
        greeting = await application.get(GreetingService)
        assert greeting.message() == "hello from the application provider"


@pytest.mark.anyio
async def test_with_providers_accepts_provider_instances(
    tmp_path: Path,
) -> None:
    """Register an application provider instance unchanged.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    application = Application(base_path=tmp_path)
    provider = GreetingServiceProvider()
    assert application.with_providers(provider) is application
    application.bootstrap_with(default_bootstrappers())

    async with application:
        greeting = await application.get(GreetingService)
        assert greeting.message() == "hello from the application provider"


def test_with_providers_allows_an_empty_declaration(
    tmp_path: Path,
) -> None:
    """Return the application without registering anything when empty.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    application = Application(base_path=tmp_path)

    assert application.with_providers() is application


@pytest.mark.parametrize("provider", [object(), int, "provider"])
def test_with_providers_rejects_non_provider_declarations(
    tmp_path: Path,
    provider: object,
) -> None:
    """Reject declarations that are neither providers nor provider classes.

    Args:
        tmp_path: Isolated application root for the composed application.
        provider: Invalid declaration supplied by the caller.
    """
    application = Application(base_path=tmp_path)

    with pytest.raises(TypeError, match="provider"):
        application.with_providers(provider)  # type: ignore[arg-type]


@pytest.mark.anyio
async def test_with_providers_rejects_registration_after_startup(
    tmp_path: Path,
) -> None:
    """Reject application providers once the container has started.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    application = Application(base_path=tmp_path)
    application.bootstrap_with(default_bootstrappers())

    async with application:
        with pytest.raises(
            ApplicationLifecycleError,
            match="precede startup",
        ):
            application.with_providers(GreetingServiceProvider)


def test_provider_registration_is_repeatable(
    tmp_path: Path,
) -> None:
    """Tolerate registering the default providers more than once.

    Duplicate provider factories resolve through the last registration,
    so repeating provider bootstrap keeps every service bound.

    Args:
        tmp_path: Isolated application root for the composed application.
    """
    application = Application(base_path=tmp_path)
    application.instance(UserProvider, AuthUserProvider([]))
    application.bootstrap_with(default_bootstrappers())

    RegisterProviders().bootstrap(application)

    assert application.bound(GuardContract)
    assert application.bound(ConcurrencyManagerContract)


@pytest.mark.anyio
@pytest.mark.parametrize("jobs", [42, "EchoJob", ["not-a-job-class"]])
async def test_queue_provider_rejects_invalid_declared_jobs(
    tmp_path: Path,
    jobs: object,
) -> None:
    """Reject queue job declarations that are not application job classes.

    Args:
        tmp_path: Isolated application root for the composed application.
        jobs: Invalid ``queue.jobs`` configuration value.
    """
    application = Application(base_path=tmp_path)
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("queue.jobs", jobs)

    async with application:
        with pytest.raises(TypeError, match="queue jobs"):
            await application.get(QueueManager)
