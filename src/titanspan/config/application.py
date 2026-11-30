"""Define standard application settings using Pydantic Settings.

The typed model feeds the application-owned configuration repository.
"""

from __future__ import annotations

# Pydantic resolves this annotation from the module namespace at runtime.
from pathlib import Path  # noqa: TC003
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, RedisDsn, model_validator
from pydantic_settings import SettingsConfigDict

from titanspan.config.settings import Settings

_HASHING_POLICY_ERROR = "Hash generation exceeds its verification limits."


class AppConfig(BaseModel):
    """Describe the application identity.

    The name appears in developer-facing output.
    """

    name: str = "Titanspan"


class DatabaseConfig(BaseModel):
    """Select the optional PostgreSQL connection.

    The database provider validates the supported SQLAlchemy dialect.
    """

    url: str | None = None


class CacheConfig(BaseModel):
    """Select a default cache backend and bound local memory.

    Cache data uses a dedicated key prefix for namespace clearing.
    """

    default: Literal["memory", "redis"] = "memory"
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


class ValidationConfig(BaseModel):
    """Set Pydantic coercion and object extraction defaults.

    Per-call validation options can override these application values.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    strict: bool = False
    from_attributes: bool = False


class HashingArgon2Config(BaseModel):
    """Validate Argon2id generation parameters during settings loading.

    Secure defaults match the native hashing service configuration.
    """

    model_config = ConfigDict(extra="forbid")

    time_cost: int = Field(default=3, ge=3, le=10)
    memory_cost: int = Field(default=65_536, ge=65_536, le=1_048_576)
    parallelism: int = Field(default=4, ge=4, le=16)
    hash_length: int = Field(default=32, ge=32, le=128)
    salt_length: int = Field(default=16, ge=16, le=128)


class HashingBcryptConfig(BaseModel):
    """Validate Bcrypt creation settings without weakening its cost.

    The native hashing adapter owns password encoding behavior.
    """

    model_config = ConfigDict(extra="forbid")

    rounds: int = Field(default=12, ge=12, le=16)
    prefix: Literal["2a", "2b"] = "2b"


class HashingVerificationConfig(BaseModel):
    """Bound accepted hash work and password input sizes.

    Applications may lower limits to reduce resource use.
    """

    model_config = ConfigDict(extra="forbid")

    max_argon2_memory_cost_kib: int = Field(
        default=262_144,
        ge=65_536,
        le=1_048_576,
    )
    max_argon2_time_cost: int = Field(default=6, ge=3, le=10)
    max_argon2_parallelism: int = Field(default=8, ge=4, le=16)
    max_argon2_hash_length: int = Field(default=128, ge=32, le=128)
    max_argon2_salt_length: int = Field(default=128, ge=16, le=128)
    max_bcrypt_rounds: int = Field(default=16, ge=12, le=16)
    max_encoded_hash_length: int = Field(default=2_048, ge=60, le=2_048)
    max_password_bytes: int = Field(
        default=1_048_576,
        ge=1,
        le=1_048_576,
    )


class HashingExecutionConfig(BaseModel):
    """Bound simultaneous expensive password hashing operations.

    The limit applies independently to each application instance.
    """

    model_config = ConfigDict(extra="forbid")

    max_concurrent_operations: int = Field(default=2, ge=1, le=8)


class HashingConfig(BaseModel):
    """Select a native password driver and its bounded parameters.

    Argon2id is the default for new password hashes.
    """

    model_config = ConfigDict(extra="forbid")

    driver: str = "argon2id"
    argon2id: HashingArgon2Config = Field(
        default_factory=HashingArgon2Config,
    )
    bcrypt: HashingBcryptConfig = Field(default_factory=HashingBcryptConfig)
    verification_limits: HashingVerificationConfig = Field(
        default_factory=HashingVerificationConfig,
    )
    execution: HashingExecutionConfig = Field(
        default_factory=HashingExecutionConfig,
    )

    @model_validator(mode="after")
    def validate_generation_policy(self) -> HashingConfig:
        """Require generated hashes to fit their verification ceilings.

        Returns:
            This validated hashing settings model.
        """
        limits = self.verification_limits
        argon2 = self.argon2id
        if self.driver == "argon2id" and (
            argon2.memory_cost > limits.max_argon2_memory_cost_kib
            or argon2.time_cost > limits.max_argon2_time_cost
            or argon2.parallelism > limits.max_argon2_parallelism
            or argon2.hash_length > limits.max_argon2_hash_length
            or argon2.salt_length > limits.max_argon2_salt_length
        ):
            raise ValueError(_HASHING_POLICY_ERROR)
        if (
            self.driver == "bcrypt"
            and self.bcrypt.rounds > limits.max_bcrypt_rounds
        ):
            raise ValueError(_HASHING_POLICY_ERROR)
        return self


class ApplicationSettings(Settings):
    """Load standard settings once during application initialization.

    Nested values use double underscores in environment variable names.
    """

    model_config = SettingsConfigDict(
        env_nested_delimiter="__",
        env_prefix="",
    )
    app: AppConfig = Field(default_factory=AppConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    ai: AIConfig = Field(default_factory=AIConfig)
    hashing: HashingConfig = Field(default_factory=HashingConfig)
    logging: dict[str, object] = Field(default_factory=dict)
    validation: ValidationConfig = Field(default_factory=ValidationConfig)
    json_logs: bool = False
    storage_root: Path | None = None


__all__ = [
    "AIConfig",
    "AppConfig",
    "ApplicationSettings",
    "CacheConfig",
    "DatabaseConfig",
    "HashingArgon2Config",
    "HashingBcryptConfig",
    "HashingConfig",
    "HashingExecutionConfig",
    "HashingVerificationConfig",
    "ValidationConfig",
]
