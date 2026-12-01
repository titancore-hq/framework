"""Define a transient service fixture for container tests.

The fixture stays isolated so each test helper module contains one class.
"""


class Service:
    """Represent a transient service used by registration tests.

    The class has no state because identity is the behavior under test.
    """


__all__ = ["Service"]
