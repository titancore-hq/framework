"""Verify configured hashing service ownership and facade resolution.

Application bootstrap supplies the shared configuration repository.
"""

from pathlib import Path

import pytest

from titancore import Application
from titancore.config import Repository
from titancore.contracts.hashing import HashManager as HashManagerContract
from titancore.facades import Hash
from titancore.hashing import HashingServiceProvider, HashManager

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_hashing_provider_and_facade(tmp_path: Path) -> None:
    """Resolve the same hashing manager through every public entry point.

    Facade calls hash and verify through the application-owned service.
    """
    app = Application(tmp_path)
    app.instance(
        Repository, Repository({"hashing": {"driver": "bcrypt", "rounds": 4}})
    )
    app.register(HashingServiceProvider())
    async with app:
        manager = await app.get(HashManager)
        assert await app.get(HashManagerContract) is manager
        assert await app.get(HashManagerContract) is manager
        assert await Hash.manager() is manager
        assert await Hash.driver() is manager.driver()
        encoded = await Hash.make("secret")
        assert await Hash.check("secret", encoded)
        assert not await Hash.needs_rehash(encoded)
    with pytest.raises(RuntimeError, match="no active application"):
        await Hash.manager()


async def test_invalid_hashing_configuration(tmp_path: Path) -> None:
    """Reject a non-mapping hashing section when resolved.

    Configuration failures remain visible through the container.
    """
    app = Application(tmp_path)
    app.instance(Repository, Repository({"hashing": []}))
    app.register(HashingServiceProvider())
    async with app:
        with pytest.raises(TypeError, match="must be a mapping"):
            await app.get(HashManager)
