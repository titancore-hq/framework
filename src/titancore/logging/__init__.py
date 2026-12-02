"""Expose the minimal framework-shaped logging component.

Expose logger and manager names through the package API.
"""

from titancore.logging.logger import Logger
from titancore.logging.manager import LogManager

__all__ = ["LogManager", "Logger"]
