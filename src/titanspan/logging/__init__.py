"""Expose the minimal framework-shaped logging component.

This declaration defines a documented Titanspan boundary.
"""

from titanspan.logging.logger import Logger
from titanspan.logging.manager import LogManager

__all__ = ["LogManager", "Logger"]
