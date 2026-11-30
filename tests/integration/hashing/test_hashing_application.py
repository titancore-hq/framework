"""Verify Hashing resolves through the app Config and Dishka graph.

The tests exercise native algorithms, the facade, FastAPI, and app isolation.
"""

from http import HTTPStatus

import anyio
import pytest
from fastapi.testclient import TestClient

from titanspan.config import Repository
from titanspan.container import FromDishka, inject
from titanspan.container.injection import current_scope
from titanspan.contracts.hashing import Hasher
from titanspan.facades import App, Hash
from titanspan.foundation import Application
from titanspan.hashing import HashingServiceProvider

pytestmark = [pytest.mark.integration, pytest.mark.architecture]


@pytest.mark.anyio
async def test_hashing_facade_and_injected_service_share_one_driver() -> None:
    """Resolve the same Bcrypt service through ASGI and the Hash facade.

    Real TestClient requests exercise FastAPI and the native Dishka provider.
    """
    repository = Repository({"hashing": {"driver": "bcrypt"}})
    application = Application(
        config_repository=repository,
        providers=(HashingServiceProvider(),),
    )

    @application.asgi.get("/hashing")
    @inject
    async def hash_password(
        hasher: FromDishka[Hasher],
    ) -> dict[str, object]:
        """Exercise asynchronous operations for one HTTP request.

        Args:
            hasher: Contract service resolved from the application container.

        Returns:
            Safe metadata and verification results.
        """
        encoded = await Hash.make_async("framework integration password")
        verified = await Hash.check_async(
            "framework integration password",
            encoded,
        )
        upgraded = await Hash.verify_and_rehash_async(
            "framework integration password",
            encoded,
        )
        metadata = Hash.inspect(encoded)
        return {
            "same_service": await App.make(Hasher) is hasher,
            "algorithm": metadata.algorithm if metadata is not None else None,
            "driver": hasher.algorithm,
            "verified": verified and upgraded.verified,
            "replacement": upgraded.replacement_hash,
            "needs_rehash": Hash.needs_rehash(encoded),
        }

    with TestClient(application.asgi) as client:
        response = client.get("/hashing")

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {
        "same_service": True,
        "algorithm": "bcrypt",
        "driver": "bcrypt",
        "verified": True,
        "replacement": None,
        "needs_rehash": False,
    }
    sync_application = Application(
        config_repository=Repository({"hashing": {"driver": "bcrypt"}}),
        providers=(HashingServiceProvider(),),
    )
    async with sync_application:
        hasher = await App.make(Hasher)
        encoded = Hash.make("synchronous integration credential")
        verified = Hash.check(
            "synchronous integration credential",
            encoded,
        )
        upgraded = Hash.verify_and_rehash(
            "synchronous integration credential",
            encoded,
        )
        assert current_scope().native.get_sync(Hasher) is hasher
        assert verified
        assert upgraded.verified
        assert upgraded.replacement_hash is None


@pytest.mark.concurrency
@pytest.mark.anyio
async def test_concurrent_applications_keep_hashers_isolated() -> None:
    """Resolve each concurrent app's own frozen hashing driver.

    Returns:
        None.
    """
    argon_application = Application(
        config_repository=Repository({"hashing": {"driver": "argon2id"}}),
        providers=(HashingServiceProvider(),),
    )
    bcrypt_application = Application(
        config_repository=Repository({"hashing": {"driver": "bcrypt"}}),
        providers=(HashingServiceProvider(),),
    )
    observed: list[str] = []

    async def resolve_in_context(application: Application) -> None:
        """Resolve the application hasher across a task checkpoint.

        Args:
            application: Application whose context this task owns.
        """
        async with application:
            hasher = await App.make(Hasher)
            await anyio.lowlevel.checkpoint()
            assert await App.make(Hasher) is hasher
            observed.append(hasher.algorithm)

    async with anyio.create_task_group() as tasks:
        tasks.start_soon(resolve_in_context, argon_application)
        tasks.start_soon(resolve_in_context, bcrypt_application)

    assert sorted(observed) == ["argon2id", "bcrypt"]
