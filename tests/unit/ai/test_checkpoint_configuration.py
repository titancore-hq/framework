"""Verify invalid retention fails before resource allocation.

Checkpoint expiration remains native and application-scoped.
"""

import pytest

from titancore.ai import AIManager

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "value", [0, -1, True, "5", float("nan"), float("inf")]
)
def test_invalid_retention(value: object) -> None:
    """Reject invalid or non-finite retention without opening transports.

    Args:
        value: Invalid configured retention in minutes.
    """
    with pytest.raises(ValueError, match="positive"):
        AIManager({"checkpoints": {"ttl_minutes": value}})
