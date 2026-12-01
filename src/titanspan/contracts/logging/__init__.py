"""Expose logging contracts.

This declaration defines a documented Titanspan boundary.
"""

from titanspan.contracts.logging.logger import Logger
from titanspan.contracts.logging.manager import LogManager

__all__ = ["LogManager", "Logger"]
