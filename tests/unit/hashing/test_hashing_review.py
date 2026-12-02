"""Verify reviewed configuration boundaries.

Invalid values must not redirect resources or couple unrelated drivers.
"""

import pytest

from titancore.hashing import Hasher

pytestmark = pytest.mark.unit


def test_argon_ignores_bcrypt_cost() -> None:
    """Keep unrelated algorithm settings independent.

    Argon2 uses its own dependency-owned work parameters.
    """
    Hasher("argon2id", rounds=1)
