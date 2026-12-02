"""Expose contracts authorization services.

Each service retains its owning module boundary.
"""

from titancore.contracts.authorization.gate import Gate
from titancore.contracts.authorization.types import Ability

__all__ = ["Ability", "Gate"]
