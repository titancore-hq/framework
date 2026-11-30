"""Expose Dishka's scope names without creating a second scope engine.

Container lifetimes remain owned and enforced by Dishka.
"""

from dishka import Scope

__all__ = ["Scope"]
