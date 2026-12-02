"""Expose event dispatch and listener contracts.

Native signal types remain in the adapter.
"""

from titancore.contracts.events.dispatcher import Dispatcher, Receiver
from titancore.contracts.events.listener import Listener

__all__ = ["Dispatcher", "Listener", "Receiver"]
