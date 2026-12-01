"""Define a shared service fixture for container tests.

The fixture supports identity assertions for singleton registrations.
"""


class Singleton:
    """Represent one application-scoped service.

    Identity checks verify shared registration behavior.
    """


__all__ = ["Singleton"]
