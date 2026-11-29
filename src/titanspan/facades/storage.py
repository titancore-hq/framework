"""Resolve the application-owned local disk.

The framework exposes one configured storage disk.
"""

from titanspan.facades.app import App
from titanspan.filesystem import LocalDisk


class Storage:
    """Access the application's local storage service.

    Configure the root in standard application settings.
    """

    @staticmethod
    async def disk(name: str = "local") -> LocalDisk:
        """Resolve the configured local disk.

        The name makes storage selection explicit.
        """
        if name != "local":
            message = "Only the local storage disk is supported."
            raise ValueError(message)
        return await App.make(LocalDisk)
