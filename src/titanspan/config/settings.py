"""Delegate typed application settings to Pydantic Settings.

Application models own their fields and environment-specific defaults.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Base model for application-owned settings.

    Concrete application models define their own fields and Pydantic Settings
    configuration. Parsing, validation, and environment sources stay delegated
    to Pydantic Settings.
    """

    model_config = SettingsConfigDict(extra="ignore")


__all__ = ["Settings"]
