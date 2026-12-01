"""Expose logging contracts.

Expose logger and manager names through the package API.
"""

from titanspan.contracts.logging.logger import Logger
from titanspan.contracts.logging.manager import LogManager

__all__ = ["LogManager", "Logger"]
