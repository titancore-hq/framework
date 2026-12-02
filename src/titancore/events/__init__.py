"""Expose application event dispatch over native signals.

Durable jobs use the independent queue module.
"""

from titancore.events.dispatcher import Dispatcher
from titancore.events.service_provider import EventsServiceProvider

__all__ = ["Dispatcher", "EventsServiceProvider"]
