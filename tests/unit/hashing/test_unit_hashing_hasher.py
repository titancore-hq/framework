"""Verify password hashing algorithms and invalid input behavior.

Real cryptographic libraries own salt generation and hash verification.
"""

import pytest

from titanspan.hashing import Hasher, HashManager

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


@pytest.mark.parametrize("driver", ["argon2id", "bcrypt"])
def test_hashes_verify_and_detect_parameter_changes(driver: str) -> None:
    """Verify passwords and reject invalid hashes.

    Salted hashes differ for repeated passwords.
    """
    hasher = Hasher(driver, rounds=4)
    encoded = hasher.make("secret")
    assert encoded != hasher.make("secret")
    assert hasher.check("secret", encoded)
    assert not hasher.check("wrong", encoded)
    assert not hasher.check("secret", "malformed")
    assert not hasher.needs_rehash(encoded)
    assert hasher.needs_rehash("malformed")
    other = Hasher("bcrypt" if driver == "argon2id" else "argon2id", rounds=5)
    assert other.needs_rehash(encoded)
    assert other.check("secret", encoded)


def test_bcrypt_cost_and_length_boundaries() -> None:
    """Detect changes in bcrypt work factor and reject truncation.

    Passwords longer than the supported byte limit are rejected.
    """
    hasher = Hasher("bcrypt", rounds=4)
    encoded = hasher.make("secret")
    assert Hasher("bcrypt", rounds=5).needs_rehash(encoded)
    assert not hasher.check("x" * 73, encoded)
    with pytest.raises(ValueError, match="72"):
        hasher.make("x" * 73)
    assert hasher.needs_rehash("$2b$bad$salt")
    with pytest.raises(ValueError, match="Unknown hashing driver"):
        Hasher("unknown")


async def test_hash_manager_uses_configured_driver() -> None:
    """Use the configured default with asynchronous password operations.

    Named drivers are cached and remain available explicitly.
    """
    manager = HashManager({"driver": "bcrypt", "rounds": 4})
    encoded = await manager.make("secret")
    assert encoded.startswith("$2b$")
    assert await manager.check("secret", encoded)
    assert not await manager.check("wrong", encoded)
    assert not manager.needs_rehash(encoded)
    assert manager.driver() is manager.driver("bcrypt")
    assert manager.driver("argon2id") is manager.driver("argon2id")


def test_invalid_cost_and_unicode_hashes() -> None:
    """Reject invalid costs and safely handle malformed encoded values.

    Invalid hashes never count as a valid match.
    """
    with pytest.raises(ValueError, match="between 4 and 31"):
        Hasher("bcrypt", rounds=3)
    hasher = Hasher()
    assert not hasher.check("password", "☃")
    assert hasher.needs_rehash("☃")
    assert Hasher("bcrypt", rounds=4).needs_rehash("$2b$04$invalid")
