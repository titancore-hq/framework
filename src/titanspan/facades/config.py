"""Resolve configuration operations from the active application.

The facade accesses the canonical repository registered with Dishka.
"""

from __future__ import annotations

from collections.abc import Callable, Generator, Mapping, Sequence
from contextlib import contextmanager

from titanspan._application_context import ApplicationContextError
from titanspan.config.exceptions import (
    ConfigCapabilityError,
    ConfigContextError,
)
from titanspan.container.injection import current_scope
from titanspan.contracts.config import (
    ConfigArray,
    ConfigDiagnostics,
    ConfigMacroRegistry,
    ConfigRepository,
    ScopedConfigOverrides,
    TypedConfigReader,
)

_MISSING_CONTEXT_ERROR = (
    "Bind an application context before using the Config facade."
)
_SCOPED_OVERRIDE_CAPABILITY = "scoped overrides"
_TYPED_RETRIEVAL_CAPABILITY = "typed retrieval"
_MACRO_CAPABILITY = "configuration macros"
_DIAGNOSTIC_CAPABILITY = "secret-safe diagnostics"


class Config:
    """Read and update the active application's configuration repository.

    Pydantic Settings validates environment and typed application settings.
    """

    @classmethod
    def repository(cls) -> ConfigRepository:
        """Return the repository owned by the active application.

        Returns:
            The repository registered under the canonical protocol.

        Raises:
            ConfigContextError: If no active application scope exists.
        """
        try:
            return current_scope().native.get_sync(ConfigRepository)
        except ApplicationContextError as error:
            raise ConfigContextError(_MISSING_CONTEXT_ERROR) from error

    @classmethod
    def has(cls, key: str) -> bool:
        """Check whether one dotted configuration path exists.

        Args:
            key: Direct key or dotted nested path.

        Returns:
            Whether the path is present, including explicit ``None``.
        """
        return cls.repository().has(key)

    @classmethod
    def get(
        cls,
        key: str | Sequence[str] | Mapping[str, object],
        default: object = None,
    ) -> object:
        """Read one or more paths with an optional fallback.

        Args:
            key: Dotted path, ordered path sequence, or per-path defaults.
            default: Shared fallback for missing paths.

        Returns:
            The selected value or a mapping keyed by requested paths.
        """
        repository = cls.repository()
        if isinstance(key, Mapping):
            return repository.get_many(key)
        if isinstance(key, str):
            return repository.get(key, default)
        return repository.get_many(key, default)

    @classmethod
    def get_many(
        cls,
        keys: Sequence[str] | Mapping[str, object],
        default: object = None,
    ) -> Mapping[str, object]:
        """Read multiple paths with shared or individual fallbacks.

        Args:
            keys: Ordered paths or path-to-fallback mapping.
            default: Shared fallback for missing paths in a sequence.

        Returns:
            Values keyed by their requested paths.
        """
        return cls.repository().get_many(keys, default)

    @classmethod
    def set(
        cls,
        key: str | Mapping[str, object],
        value: object = None,
    ) -> None:
        """Set one dotted path or apply a mapping of assignments.

        Args:
            key: Dotted path or mapping of paths to values.
            value: Value used when ``key`` is a path.
        """
        repository = cls.repository()
        if isinstance(key, Mapping):
            repository.set(key)
        else:
            repository.set(key, value)

    @classmethod
    def all(cls) -> Mapping[str, object]:
        """Return a configuration snapshot for the active application.

        Returns:
            A mapping of top-level namespaces to values.
        """
        return cls.repository().all()

    @classmethod
    def string(
        cls,
        key: str,
        default: str | Callable[[], str] | None = None,
    ) -> str:
        """Read a value that must have the exact ``str`` type.

        Args:
            key: Dotted configuration path.
            default: Optional fallback value or zero-argument callback.

        Returns:
            The configured string.

        Raises:
            ConfigCapabilityError: If typed retrieval is unavailable.
            ConfigValueError: If the value has a different type.
        """
        return cls._typed_repository().string(key, default)

    @classmethod
    def integer(
        cls,
        key: str,
        default: int | Callable[[], int] | None = None,
    ) -> int:
        """Read a value that must have the exact ``int`` type.

        Args:
            key: Dotted configuration path.
            default: Optional fallback value or zero-argument callback.

        Returns:
            The configured integer.

        Raises:
            ConfigCapabilityError: If typed retrieval is unavailable.
        """
        return cls._typed_repository().integer(key, default)

    @classmethod
    def float(
        cls,
        key: str,
        default: float | Callable[[], float] | None = None,
    ) -> float:
        """Read a value that must have the exact ``float`` type.

        Args:
            key: Dotted configuration path.
            default: Optional fallback value or zero-argument callback.

        Returns:
            The configured floating-point value.

        Raises:
            ConfigCapabilityError: If typed retrieval is unavailable.
        """
        return cls._typed_repository().float(key, default)

    @classmethod
    def boolean(
        cls,
        key: str,
        default: bool | Callable[[], bool] | None = None,
    ) -> bool:
        """Read a value that must have the exact ``bool`` type.

        Args:
            key: Dotted configuration path.
            default: Optional fallback value or zero-argument callback.

        Returns:
            The configured boolean.

        Raises:
            ConfigCapabilityError: If typed retrieval is unavailable.
        """
        return cls._typed_repository().boolean(key, default)

    @classmethod
    def array(
        cls,
        key: str,
        default: ConfigArray | Callable[[], ConfigArray] | None = None,
    ) -> ConfigArray:
        """Read a mapping or list without coercing its contents.

        Args:
            key: Dotted configuration path.
            default: Optional fallback value or zero-argument callback.

        Returns:
            The configured mapping or list.

        Raises:
            ConfigCapabilityError: If typed retrieval is unavailable.
        """
        return cls._typed_repository().array(key, default)

    @classmethod
    def prepend(cls, key: str, value: object) -> None:
        """Insert a value at the start of a list-valued setting.

        Args:
            key: Dotted path to the list setting.
            value: Value inserted at index zero.
        """
        cls.repository().prepend(key, value)

    @classmethod
    def push(cls, key: str, value: object) -> None:
        """Append a value to a list-valued setting.

        Args:
            key: Dotted path to the list setting.
            value: Value appended after existing items.
        """
        cls.repository().push(key, value)

    @classmethod
    def redacted(cls) -> Mapping[str, object]:
        """Return configuration diagnostics with secret values redacted.

        Returns:
            A secret-safe snapshot of the active repository.

        Raises:
            ConfigCapabilityError: If diagnostics are unavailable.
        """
        repository = cls.repository()
        if not isinstance(repository, ConfigDiagnostics):
            raise ConfigCapabilityError(_DIAGNOSTIC_CAPABILITY)
        return repository.redacted()

    @classmethod
    def macro(
        cls,
        name: str,
        callback: Callable[..., object],
    ) -> None:
        """Register a named callback on the repository's macro capability.

        Args:
            name: Public macro name.
            callback: Callback stored for explicit invocation.
        """
        cls._macro_repository().macro(name, callback)

    @classmethod
    def mixin(cls, mixin: object, replace: bool = True) -> None:
        """Register callback factories exposed by one mixin object.

        Args:
            mixin: Object whose callable methods create callbacks.
            replace: Whether an existing macro may be replaced.
        """
        cls._macro_repository().mixin(mixin, replace)

    @classmethod
    def has_macro(cls, name: str) -> bool:
        """Check whether the active repository has a named macro.

        Args:
            name: Macro name to inspect.

        Returns:
            Whether the macro exists.
        """
        return cls._macro_repository().has_macro(name)

    @classmethod
    def flush_macros(cls) -> None:
        """Clear macros owned by the repository's macro registry.

        The repository's normal macro registration remains available.
        """
        cls._macro_repository().flush_macros()

    @classmethod
    def call_macro(
        cls,
        name: str,
        *args: object,
        **kwargs: object,
    ) -> object:
        """Invoke a macro without dynamic facade attribute lookup.

        Args:
            name: Registered macro name.
            *args: Positional values passed to the callback.
            **kwargs: Named values passed to the callback.

        Returns:
            The macro callback result.
        """
        return cls._macro_repository().call_macro(name, *args, **kwargs)

    @classmethod
    @contextmanager
    def override(
        cls,
        values: Mapping[str, object],
    ) -> Generator[None, None, None]:
        """Apply temporary repository overrides in the current context.

        Args:
            values: Dotted paths and values visible during this context.

        Yields:
            Control while the override is active.

        Raises:
            ConfigCapabilityError: If scoped overrides are unavailable.
        """
        repository = cls.repository()
        if not isinstance(repository, ScopedConfigOverrides):
            raise ConfigCapabilityError(_SCOPED_OVERRIDE_CAPABILITY)
        with repository.override(values):
            yield

    @classmethod
    def _typed_repository(cls) -> TypedConfigReader:
        """Resolve the optional typed access capability.

        Returns:
            The active typed configuration reader.

        Raises:
            ConfigCapabilityError: If typed access is unavailable.
        """
        repository = cls.repository()
        if not isinstance(repository, TypedConfigReader):
            raise ConfigCapabilityError(_TYPED_RETRIEVAL_CAPABILITY)
        return repository

    @classmethod
    def _macro_repository(cls) -> ConfigMacroRegistry:
        """Resolve the optional macro capability.

        Returns:
            The active repository's macro registry.

        Raises:
            ConfigCapabilityError: If macros are unavailable.
        """
        repository = cls.repository()
        if not isinstance(repository, ConfigMacroRegistry):
            raise ConfigCapabilityError(_MACRO_CAPABILITY)
        return repository


__all__ = ["Config"]
