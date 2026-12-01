"""Define a replacement service fixture for container tests.

The fixture identifies successful rebind operations by its concrete type.
"""


class Replacement:
    """Represent a service used by replacement tests.

    Its type identifies a successful rebind.
    """


__all__ = ["Replacement"]
