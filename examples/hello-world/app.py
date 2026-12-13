"""Compose the example API application and its separate HTTP kernel.

API declarations live in routes/api.py and use framework service resolution.
"""

from pathlib import Path

from service_provider import ExampleServiceProvider

from titancore import Application
from titancore.foundation.http import Kernel

application = Application(Path(__file__).resolve().parent)
application.with_providers(ExampleServiceProvider)
kernel = Kernel(application)
app = kernel.asgi

__all__ = ["app", "application", "kernel"]
