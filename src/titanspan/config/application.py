"""Validate configuration for the standard application bootstrap.

Pydantic Settings owns environment loading and conversion.
"""

from pathlib import Path

from pydantic import BaseModel, Field, RedisDsn
from pydantic_settings import SettingsConfigDict

from titanspan.config.settings import Settings


class AppConfig(BaseModel):
    """Describe the application itself.

    The name identifies the application in developer-facing output.
    """

    name: str = "Titanspan"


class DatabaseConfig(BaseModel):
    """Select the optional PostgreSQL connection.

    The database provider validates its supported SQLAlchemy dialect.
    """

    url: str | None = None


class CacheConfig(BaseModel):
    """Select Redis and bound the local memory store.

    Cache data uses a dedicated key prefix for clearing.
    """

    url: RedisDsn | None = None
    memory_size: int = Field(default=256, gt=0)
    prefix: str = Field(
        default="titanspan:cache:",
        pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.:-]*:$",
    )


class AIConfig(BaseModel):
    """Hold optional application model identifiers.

    The application model provider selects the corresponding integration.
    """

    model: str | None = None


class ApplicationSettings(Settings):
    """Load standard settings once during application initialization.

    Nested values use double underscores in environment variable names.
    """

    model_config = SettingsConfigDict(env_nested_delimiter="__")
    app: AppConfig = Field(default_factory=AppConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    ai: AIConfig = Field(default_factory=AIConfig)
    json_logs: bool = False
    storage_root: Path | None = None


__all__ = ["ApplicationSettings"]
