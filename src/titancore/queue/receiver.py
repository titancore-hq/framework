"""Retain native receiving while preserving unacknowledged failed saves.

Taskiq's public callback flag prevents ACK after result persistence fails.
"""

import asyncio

from taskiq import AckableMessage
from taskiq.receiver import Receiver as BaseReceiver

from titancore.queue.exceptions import JobFailedError


class Receiver(BaseReceiver):
    """Stop accepting work when a native callback cannot safely acknowledge.

    Native stream recovery owns redelivery after worker restart.
    """

    async def listen(self, finish_event: asyncio.Event) -> None:
        """Run the native receiver and surface delivery-storage failures.

        Args:
            finish_event: Application-owned graceful stop request.
        """
        self._finish = finish_event
        self._failed = False
        await super().listen(finish_event)
        if self._failed:
            raise JobFailedError

    async def callback(
        self, message: bytes | AckableMessage, raise_err: bool = True
    ) -> None:
        """Drain the receiver without acknowledging a failed native save.

        Args:
            message: Native acknowledged-delivery envelope.
            raise_err: Native compatibility parameter; failures stop delivery.
        """
        del raise_err
        try:
            await super().callback(message, raise_err=True)
        except Exception:
            self._failed = True
            self._finish.set()


__all__: list[str] = []
