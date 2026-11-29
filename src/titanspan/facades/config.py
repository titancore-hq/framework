"""Read application-owned settings from the active container.

Pydantic controls validation and field representation.
"""

from titanspan.config.settings import Settings
from titanspan.container.injection import current_scope
from titanspan.support import data_get


class Config:
    """Read dotted configuration keys inside an application scope.

    Values come from the validated settings instance.
    """

    @staticmethod
    def get(key: str, default: object = None) -> object:
        """Select a value from the current settings.

        Args:
            key: Dot-separated configuration key.
            default: Fallback for an absent key.

        Returns:
            The selected value or fallback.
        """
        settings = current_scope().native.get_sync(Settings)
        return data_get(settings.model_dump(), key, default)
