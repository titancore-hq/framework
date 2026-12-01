"""Expose the minimal framework-shaped logging component.

Expose logger and manager names through the package API.
"""

from titanspan.logging.logger import Logger
from titanspan.logging.manager import LogManager

__all__ = ["LogManager", "Logger"]
