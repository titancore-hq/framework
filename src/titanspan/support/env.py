"""Represent the application environment.

Environment-specific normalization is applied when values are loaded.
"""

from titanspan.support.mapping_repository import MappingRepository


class Env(MappingRepository):
    """Store environment values using the shared mapping operations.

    The bootstrapper supplies the initial values.
    """

    _value_label = "Environment variable"

    @staticmethod
    def normalise(value: str) -> object:
        """Convert reserved environment values to Python values.

        This declaration defines a documented Titanspan boundary.
        """
        match value.lower():
            case "true" | "(true)":
                return True

            case "false" | "(false)":
                return False

            case "empty" | "(empty)":
                return ""

            case "null" | "(null)":
                return None

            case _:
                return value
