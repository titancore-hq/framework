"""Expose contracts authorization services.

Each service retains its owning module boundary.
"""

from titanspan.contracts.authorization.gate import Gate
from titanspan.contracts.authorization.types import Ability

__all__ = ["Ability", "Gate"]
