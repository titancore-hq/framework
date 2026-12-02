"""Expose logging contracts.

Expose logger and manager names through the package API.
"""

from titancore.contracts.logging.logger import Logger
from titancore.contracts.logging.manager import LogManager

__all__ = ["LogManager", "Logger"]
