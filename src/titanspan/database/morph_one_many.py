"""Provide explicit polymorphic one-to-one and one-to-many relations.

The relation binds safe discriminator values to the native model query API.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, cast

from sqlalchemy import inspect as sa_inspect

from titanspan.database._persistence import is_unique_constraint_violation
from titanspan.database.exceptions import (
    DatabaseConfigurationError,
    DatabaseQueryError,
    DatabaseTransactionError,
)
from titanspan.database.model_collection import ModelCollection
from titanspan.database.morph import MorphTo
from titanspan.facades.database import DB

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from typing import ClassVar

    from titanspan.contracts.database import DatabaseService
    from titanspan.database.orm_builder import ModelQueryBuilder

    class _MorphModel[ModelT](Protocol):
        """Describe native model methods used by relation persistence.

        The protocol remains private to the adapter boundary.
        """

        connection: ClassVar[str | None]

        @property
        def exists(self) -> bool:
            """Whether this instance has a persisted ORM identity.

            Returns:
                Whether SQLAlchemy reports a persistent or detached identity.
            """
            ...

        @classmethod
        def query(cls) -> ModelQueryBuilder[ModelT]:
            """Return the native ORM builder for the mapped model.

            Returns:
                The application-owned query builder.
            """
            ...

        def fill(self, attributes: Mapping[str, object]) -> Self:
            """Assign mass-assignable attributes to the mapped model.

            Args:
                attributes: Candidate values accepted by model fill rules.

            Returns:
                This model instance.
            """
            ...

        def save_or_fail(self) -> bool:
            """Persist this model through its native Unit of Work.

            Returns:
                Whether the model was persisted.
            """
            ...

        async def save_or_fail_async(self) -> bool:
            """Persist this model through its async Unit of Work.

            Returns:
                Whether the model was persisted.
            """
            ...


_MORPH_ONE_MANY_CACHE_KEY = "titanspan_morph_one_many_results"
type _MorphOneManyCacheEntry = tuple[object, str, object, object]


class MorphOne[RelatedT]:
    """Declare an explicit polymorphic one-to-one relationship.

    Args:
        related_model: Child class storing the discriminator and foreign key.
        type_column: Child-model discriminator attribute.
        foreign_key: Child-model attribute referencing the owner key.
        owner_key: Mapped key attribute on the declaring parent model.
        chaperone: Whether eager loads cache matching parent inverses.
    """

    def __init__(
        self,
        related_model: type[RelatedT],
        type_column: str,
        foreign_key: str,
        owner_key: str,
        default: Mapping[str, object] | None = None,
        chaperone: bool = False,
    ) -> None:
        """Store the validated child and mapped relationship attributes.

        Args:
            related_model: Child class storing the discriminator and key.
            type_column: Child-model discriminator attribute.
            foreign_key: Child-model attribute referencing the owner key.
            owner_key: Mapped key attribute on the declaring parent model.
            default: Optional attributes for a transient missing child.
            chaperone: Whether eager loads cache matching parent inverses.
        """
        self.related_model = related_model
        self.type_column = type_column
        self.foreign_key = foreign_key
        self.owner_key = owner_key
        self.default_attributes = None if default is None else dict(default)
        self.chaperone = chaperone
        self._relationship_name: str | None = None

    def __set_name__(self, _owner: type[object], name: str) -> None:
        """Remember the parent attribute used to cache eager results.

        Args:
            _owner: Parent class supplied by the descriptor protocol.
            name: Python attribute mapped to this relation.
        """
        self._relationship_name = name

    def __get__(
        self,
        instance: object | None,
        _owner: type[object] | None = None,
    ) -> MorphOneRelation[RelatedT]:
        """Bind explicit query and persistence operations to one parent.

        Args:
            instance: Parent instance receiving this descriptor.
            _owner: Parent class supplied by Python's descriptor protocol.

        Returns:
            A bound relation with explicit sync and async operations.

        Raises:
            AttributeError: If accessed on a class without a parent instance.
            DatabaseConfigurationError: If mapped columns are invalid.
        """
        if instance is None:
            message = "A polymorphic relation requires a model instance."
            raise AttributeError(message)
        relation = MorphOneRelation(
            instance,
            self.related_model,
            type_column=self.type_column,
            foreign_key=self.foreign_key,
            owner_key=self.owner_key,
            relationship_name=self._relationship_name or "",
        )
        return relation.with_default(self.default_attributes)


class MorphMany[RelatedT]:
    """Declare an explicit polymorphic one-to-many relationship.

    Args:
        related_model: Child class storing the discriminator and foreign key.
        type_column: Child-model discriminator attribute.
        foreign_key: Child-model attribute referencing the owner key.
        owner_key: Mapped key attribute on the declaring parent model.
        chaperone: Whether eager loads cache matching parent inverses.
    """

    def __init__(
        self,
        related_model: type[RelatedT],
        type_column: str,
        foreign_key: str,
        owner_key: str,
        chaperone: bool = False,
    ) -> None:
        """Store the validated child and mapped relationship attributes.

        Args:
            related_model: Child class storing the discriminator and key.
            type_column: Child-model discriminator attribute.
            foreign_key: Child-model attribute referencing the owner key.
            owner_key: Mapped key attribute on the declaring parent model.
            chaperone: Whether eager loads cache this parent on child inverses.
        """
        self.related_model = related_model
        self.type_column = type_column
        self.foreign_key = foreign_key
        self.owner_key = owner_key
        self.chaperone = chaperone
        self._relationship_name: str | None = None

    def __set_name__(self, _owner: type[object], name: str) -> None:
        """Remember the parent attribute used to cache eager results.

        Args:
            _owner: Parent class supplied by the descriptor protocol.
            name: Python attribute mapped to this relation.
        """
        self._relationship_name = name

    def __get__(
        self,
        instance: object | None,
        _owner: type[object] | None = None,
    ) -> MorphManyRelation[RelatedT]:
        """Bind explicit query and persistence operations to one parent.

        Args:
            instance: Parent instance receiving this descriptor.
            _owner: Parent class supplied by Python's descriptor protocol.

        Returns:
            A bound relation with explicit sync and async operations.

        Raises:
            AttributeError: If accessed on a class without a parent instance.
            DatabaseConfigurationError: If mapped columns are invalid.
        """
        if instance is None:
            message = "A polymorphic relation requires a model instance."
            raise AttributeError(message)
        return MorphManyRelation(
            instance,
            self.related_model,
            type_column=self.type_column,
            foreign_key=self.foreign_key,
            owner_key=self.owner_key,
            relationship_name=self._relationship_name or "",
        )


class _MorphOneOrManyRelation[RelatedT]:
    """Bind polymorphic child queries and writes to one mapped parent.

    Subclasses select either one row or a model collection from this query.
    """

    def __init__(
        self,
        parent: object,
        related_model: type[RelatedT],
        *,
        type_column: str,
        foreign_key: str,
        owner_key: str,
        relationship_name: str = "",
    ) -> None:
        """Validate mapper attributes and retain their owning model objects.

        Args:
            parent: Owner instance whose key identifies matching children.
            related_model: Mapped child class with polymorphic key columns.
            type_column: Child-model discriminator attribute.
            foreign_key: Child-model attribute referencing the owner key.
            owner_key: Mapped key attribute on the declaring parent model.
            relationship_name: Parent attribute used for eager result state.

        Raises:
            DatabaseConfigurationError: If a declared field is unmapped.
            ValueError: If mapped attribute names are invalid or duplicated.
        """
        names = (type_column, foreign_key, owner_key)
        if any(not _is_non_empty_string(name) for name in names):
            message = "Polymorphic mapped attribute names must not be empty."
            raise ValueError(message)
        if type_column == foreign_key:
            message = "Polymorphic type and foreign-key columns must differ."
            raise ValueError(message)
        if not _is_mapped_model(type(parent)):
            message = "The polymorphic owner must be a mapped model class."
            raise DatabaseConfigurationError(message)
        if not _is_mapped_model(related_model):
            message = "The polymorphic child must be a mapped model class."
            raise DatabaseConfigurationError(message)
        if not _is_mapped_column(type(parent), owner_key):
            message = "The polymorphic owner key must be a mapped column."
            raise DatabaseConfigurationError(message)
        if not _is_mapped_column(related_model, type_column):
            message = "The polymorphic type attribute must be a mapped column."
            raise DatabaseConfigurationError(message)
        if not _is_mapped_column(related_model, foreign_key):
            message = "The polymorphic foreign key must be a mapped column."
            raise DatabaseConfigurationError(message)
        self._parent = parent
        self._related_model = related_model
        self._type_column = type_column
        self._foreign_key = foreign_key
        self._owner_key = owner_key
        self._relationship_name = relationship_name
        self._chaperone = False
        for model_type in type(parent).__mro__:
            descriptor = vars(model_type).get(relationship_name)
            if isinstance(descriptor, MorphOne | MorphMany):
                self._chaperone = descriptor.chaperone
                break

    def _remember_chaperoned_parent(
        self,
        service: DatabaseService,
        alias: str,
        owner_key: object,
        related_model: object,
    ) -> None:
        """Cache this parent on one explicitly matching MorphTo inverse.

        Args:
            service: Database service that performed the eager load.
            alias: Trusted morph alias used to select this parent.
            owner_key: Parent-side key matched by the child foreign key.
            related_model: Child whose inverse cache receives this parent.

        Raises:
            DatabaseConfigurationError: If the child inverse is missing or
                ambiguous for this parent relationship.
        """
        matches: list[MorphTo[object]] = []
        seen_names: set[str] = set()
        for model_type in type(related_model).__mro__:
            for name, candidate in vars(model_type).items():
                if name in seen_names:
                    continue
                seen_names.add(name)
                if not isinstance(candidate, MorphTo):
                    continue
                inverse = cast("MorphTo[object]", candidate)
                if (
                    inverse.type_column == self._type_column
                    and inverse.foreign_key == self._foreign_key
                    and inverse.owner_key == self._owner_key
                    and type(self._parent) in inverse.target_models
                ):
                    matches.append(inverse)
        if len(matches) != 1:
            message = (
                "Chaperoned polymorphic children require exactly one matching "
                "MorphTo inverse."
            )
            raise DatabaseConfigurationError(message)
        # Reuse MorphTo's cache so service and key changes invalidate it.
        relation = matches[0].__get__(related_model, type(related_model))
        relation.remember_eager_target(
            service,
            alias,
            owner_key,
            self._parent,
        )

    def query(self) -> ModelQueryBuilder[RelatedT]:
        """Build a child query constrained to this parent and trusted alias.

        Returns:
            The native model query builder scoped by type and owner key.

        Raises:
            DatabaseConfigurationError: If the active app lacks an alias.
            DatabaseQueryError: If the parent has no mapped key value.
        """
        alias, key = self._association_values()
        related_model = cast(
            "type[_MorphModel[RelatedT]]",
            self._related_model,
        )
        return (
            related_model.query()
            .where(self._foreign_key, key)
            .where(self._type_column, alias)
        )

    def first_or_new(
        self,
        attributes: Mapping[str, object],
        values: Mapping[str, object] | None = None,
    ) -> RelatedT:
        """Find a child in this relation or build a trusted transient child.

        Args:
            attributes: Equality constraints used within this parent relation.
            values: Additional mass-assignable values for a new child.

        Returns:
            The matching child or an unsaved child associated with this owner.
        """
        existing = self.query().where(attributes).first()
        if existing is not None:
            return existing
        creation_values = dict(attributes)
        if values is not None:
            creation_values.update(values)
        model = self._new_related_model(creation_values)
        self._set_association(model)
        return model

    async def first_or_new_async(
        self,
        attributes: Mapping[str, object],
        values: Mapping[str, object] | None = None,
    ) -> RelatedT:
        """Asynchronously find or build a child scoped to this owner.

        Args:
            attributes: Equality constraints used within this parent relation.
            values: Additional mass-assignable values for a new child.

        Returns:
            The matching child or an unsaved child associated with this owner.
        """
        existing = await self.query().where(attributes).first_async()
        if existing is not None:
            return existing
        creation_values = dict(attributes)
        if values is not None:
            creation_values.update(values)
        model = self._new_related_model(creation_values)
        self._set_association(model)
        return model

    def first_or_create(
        self,
        attributes: Mapping[str, object],
        values: Mapping[str, object] | None = None,
    ) -> RelatedT:
        """Find or insert a child, recovering only scoped unique races.

        Args:
            attributes: Equality constraints used within this parent relation.
            values: Additional mass-assignable values for a new child.

        Returns:
            The existing or newly persisted child for this owner.

        Raises:
            DatabaseTransactionError: If persistence fails for a non-unique
                reason or a conflicting row is outside this relation.
        """
        model = self.first_or_new(attributes, values)
        if cast("_MorphModel[RelatedT]", model).exists:
            return model
        service = DB.resolve_service()
        model_type = cast(
            "type[_MorphModel[RelatedT]]",
            self._related_model,
        )
        with service.transaction(model_type.connection):
            try:
                with service.transaction(model_type.connection):
                    self._set_association(model, service)
                    cast("_MorphModel[RelatedT]", model).save_or_fail()
            except DatabaseTransactionError as error:
                if not is_unique_constraint_violation(error):
                    raise
                existing = self.query().where(attributes).first()
                if existing is None:
                    raise
                return existing
        return model

    async def first_or_create_async(
        self,
        attributes: Mapping[str, object],
        values: Mapping[str, object] | None = None,
    ) -> RelatedT:
        """Asynchronously find or insert this relation's child safely.

        Args:
            attributes: Equality constraints used within this parent relation.
            values: Additional mass-assignable values for a new child.

        Returns:
            The existing or newly persisted child for this owner.

        Raises:
            DatabaseTransactionError: If persistence fails for a non-unique
                reason or a conflicting row is outside this relation.
        """
        model = await self.first_or_new_async(attributes, values)
        if cast("_MorphModel[RelatedT]", model).exists:
            return model
        service = DB.resolve_service()
        model_type = cast(
            "type[_MorphModel[RelatedT]]",
            self._related_model,
        )
        async with service.transaction_async(model_type.connection):
            try:
                async with service.transaction_async(model_type.connection):
                    self._set_association(model, service)
                    await cast(
                        "_MorphModel[RelatedT]",
                        model,
                    ).save_or_fail_async()
            except DatabaseTransactionError as error:
                if not is_unique_constraint_violation(error):
                    raise
                existing = await self.query().where(attributes).first_async()
                if existing is None:
                    raise
                return existing
        return model

    def update_or_create(
        self,
        attributes: Mapping[str, object],
        values: Mapping[str, object],
    ) -> RelatedT:
        """Update a matching child or create one inside this owner relation.

        Args:
            attributes: Equality constraints used within this parent relation.
            values: Mass-assignable values for an existing or new child.

        Returns:
            The persisted child associated with this owner.
        """
        service = DB.resolve_service()
        model_type = cast(
            "type[_MorphModel[RelatedT]]",
            self._related_model,
        )
        with service.transaction(model_type.connection):
            model = self.query().where(attributes).first()
            if model is None:
                model = self.first_or_create(attributes, values)
            elif values:
                cast("_MorphModel[RelatedT]", model).fill(values)
                self._set_association(model, service)
                cast("_MorphModel[RelatedT]", model).save_or_fail()
        return model

    async def update_or_create_async(
        self,
        attributes: Mapping[str, object],
        values: Mapping[str, object],
    ) -> RelatedT:
        """Asynchronously update or create a child scoped to this owner.

        Args:
            attributes: Equality constraints used within this parent relation.
            values: Mass-assignable values for an existing or new child.

        Returns:
            The persisted child associated with this owner.
        """
        service = DB.resolve_service()
        model_type = cast(
            "type[_MorphModel[RelatedT]]",
            self._related_model,
        )
        async with service.transaction_async(model_type.connection):
            model = await self.query().where(attributes).first_async()
            if model is None:
                model = await self.first_or_create_async(attributes, values)
            elif values:
                cast("_MorphModel[RelatedT]", model).fill(values)
                self._set_association(model, service)
                await cast(
                    "_MorphModel[RelatedT]",
                    model,
                ).save_or_fail_async()
        return model

    def create(self, attributes: Mapping[str, object]) -> RelatedT:
        """Create one child while enforcing trusted owner columns.

        Args:
            attributes: Child attributes accepted by its mass-assignment rules.

        Returns:
            The persisted child with this relation's type and owner key.

        Raises:
            DatabaseConfigurationError: If the active app lacks an alias.
            DatabaseQueryError: If this parent has no mapped key value.
        """
        model = self._new_related_model(attributes)
        self._set_association(model)
        cast("_MorphModel[RelatedT]", model).save_or_fail()
        return model

    async def create_async(
        self,
        attributes: Mapping[str, object],
    ) -> RelatedT:
        """Asynchronously create one child for this parent.

        Args:
            attributes: Child attributes accepted by its mass-assignment rules.

        Returns:
            The persisted child with this relation's type and owner key.

        Raises:
            DatabaseConfigurationError: If the active app lacks an alias.
            DatabaseQueryError: If this parent has no mapped key value.
        """
        model = self._new_related_model(attributes)
        self._set_association(model)
        await cast("_MorphModel[RelatedT]", model).save_or_fail_async()
        return model

    def save(self, model: RelatedT) -> RelatedT:
        """Associate and persist one existing child synchronously.

        Args:
            model: Child instance to attach to this parent.

        Returns:
            The persisted child.

        Raises:
            DatabaseConfigurationError: If the child class is invalid.
            DatabaseQueryError: If this parent has no mapped key value.
        """
        self._set_association(model)
        cast("_MorphModel[RelatedT]", model).save_or_fail()
        return model

    async def save_async(self, model: RelatedT) -> RelatedT:
        """Associate and persist one existing child asynchronously.

        Args:
            model: Child instance to attach to this parent.

        Returns:
            The persisted child.

        Raises:
            DatabaseConfigurationError: If the child class is invalid.
            DatabaseQueryError: If this parent has no mapped key value.
        """
        self._set_association(model)
        await cast("_MorphModel[RelatedT]", model).save_or_fail_async()
        return model

    def dissociate(self, model: RelatedT) -> None:
        """Clear both nullable polymorphic fields on an associated child.

        Args:
            model: Child instance to detach from this parent.

        Raises:
            DatabaseConfigurationError: If either child field is not nullable.
            DatabaseQueryError: If the child does not belong to this parent.
        """
        alias, key = self._association_values()
        if not isinstance(model, self._related_model):
            message = "The polymorphic child has an incompatible model type."
            raise DatabaseConfigurationError(message)
        if (
            getattr(model, self._type_column) != alias
            or getattr(
                model,
                self._foreign_key,
            )
            != key
        ):
            message = "The polymorphic child does not belong to this parent."
            raise DatabaseQueryError(message)
        if not _is_nullable_column(self._related_model, self._type_column):
            message = "The polymorphic type column must be nullable to detach."
            raise DatabaseConfigurationError(message)
        if not _is_nullable_column(self._related_model, self._foreign_key):
            message = "The polymorphic foreign key must be nullable to detach."
            raise DatabaseConfigurationError(message)
        self._clear_eager_result()
        setattr(model, self._type_column, None)
        setattr(model, self._foreign_key, None)

    def _new_related_model(
        self,
        attributes: Mapping[str, object],
    ) -> RelatedT:
        """Construct and mass-assign a new child before trusted key updates.

        Args:
            attributes: Candidate values filtered by child fillable rules.

        Returns:
            A transient mapped child instance.
        """
        model_type = cast(
            "type[_MorphModel[RelatedT]]",
            self._related_model,
        )
        return cast("RelatedT", model_type().fill(attributes))

    def _set_association(
        self,
        model: RelatedT,
        service: DatabaseService | None = None,
    ) -> None:
        """Set validated discriminator and owner values on a child instance.

        Args:
            model: Mapped child instance receiving this relation's keys.
            service: Optional service already selected by the batch write.

        Raises:
            DatabaseConfigurationError: If the child has an incompatible type
                or the parent class has no trusted alias.
            DatabaseQueryError: If the parent key is null.
        """
        if not isinstance(model, self._related_model):
            message = "The polymorphic child has an incompatible model type."
            raise DatabaseConfigurationError(message)
        alias, key = self._association_values(service)
        self._clear_eager_result()
        setattr(model, self._type_column, alias)
        setattr(model, self._foreign_key, key)

    def _association_values(
        self,
        service: DatabaseService | None = None,
    ) -> tuple[str, object]:
        """Return this parent's trusted discriminator and mapped key.

        Args:
            service: Optional application service already selected by a query.

        Returns:
            The configured alias and non-null owner key.

        Raises:
            DatabaseConfigurationError: If the active app lacks an alias.
            DatabaseQueryError: If the owner key has not been assigned.
        """
        active_service = service or DB.resolve_service()
        alias = active_service.morph_alias_for(type(self._parent))
        if alias is None:
            message = "The parent has no trusted morph alias in this app."
            raise DatabaseConfigurationError(message)
        key = getattr(self._parent, self._owner_key)
        if key is None:
            message = "The polymorphic owner requires a non-null owner key."
            raise DatabaseQueryError(message)
        return alias, key

    def target_for_eager_loading(
        self,
        service: DatabaseService,
    ) -> tuple[str, object] | None:
        """Return this relation's trusted alias and key for batched loading.

        Args:
            service: Database service that owns the application morph map.

        Returns:
            Trusted parent alias and owner key, or ``None`` for a null key.

        Raises:
            DatabaseConfigurationError: If the parent has no trusted alias.
        """
        owner_key = getattr(self._parent, self._owner_key)
        if owner_key is None:
            return None
        alias = service.morph_alias_for(type(self._parent))
        if alias is None:
            message = "The parent has no trusted morph alias in this app."
            raise DatabaseConfigurationError(message)
        return alias, owner_key

    def _store_eager_result(
        self,
        service: DatabaseService,
        alias: str,
        owner_key: object,
        result: object,
    ) -> None:
        """Cache related rows loaded for this parent and app service.

        Args:
            service: Database service that performed the target query.
            alias: Trusted morph discriminator for this parent class.
            owner_key: Parent key used by the batched child query.
            result: Relation value assembled from the matching child rows.
        """
        if not self._relationship_name:
            return
        info = cast("dict[str, object]", sa_inspect(self._parent).info)
        cache_value = info.setdefault(_MORPH_ONE_MANY_CACHE_KEY, {})
        cache = cast(
            "dict[str, _MorphOneManyCacheEntry]",
            cache_value,
        )
        cache[self._relationship_name] = (
            service,
            alias,
            owner_key,
            result,
        )

    def _cached_eager_result(
        self,
        service: DatabaseService,
        alias: str,
        owner_key: object,
    ) -> tuple[bool, object | None]:
        """Read a matching per-instance eager result without opening a query.

        Args:
            service: Database service resolving this relation.
            alias: Current trusted morph discriminator.
            owner_key: Current mapped parent key.

        Returns:
            Whether a cached result matches and its stored value.
        """
        if not self._relationship_name:
            return False, None
        info = cast("dict[str, object]", sa_inspect(self._parent).info)
        cache_value = info.get(_MORPH_ONE_MANY_CACHE_KEY)
        if not isinstance(cache_value, dict):
            return False, None
        cache = cast(
            "dict[str, _MorphOneManyCacheEntry]",
            cache_value,
        )
        entry = cache.get(self._relationship_name)
        if entry is None:
            return False, None
        cached_service, cached_alias, cached_key, result = entry
        if (
            cached_service is not service
            or cached_alias != alias
            or cached_key != owner_key
        ):
            cache.pop(self._relationship_name, None)
            return False, None
        return True, result

    def _clear_eager_result(self) -> None:
        """Discard one cached value before changing its child association.

        The cache describes all current children for one parent, so writes
        through this relation must invalidate it before changing mapped keys.
        """
        if not self._relationship_name:
            return
        info = cast("dict[str, object]", sa_inspect(self._parent).info)
        cache_value = info.get(_MORPH_ONE_MANY_CACHE_KEY)
        if not isinstance(cache_value, dict):
            return
        cache = cast(
            "dict[str, _MorphOneManyCacheEntry]",
            cache_value,
        )
        cache.pop(self._relationship_name, None)


class MorphOneRelation[RelatedT](_MorphOneOrManyRelation[RelatedT]):
    """Resolve or mutate one child row for a polymorphic parent.

    Database access occurs only through explicit query and resolution methods.
    """

    _default_attributes: Mapping[str, object] | None = None

    def with_default(
        self,
        default_attributes: Mapping[str, object] | None,
    ) -> Self:
        """Set transient attributes used when this relation has no child.

        Args:
            default_attributes: Optional values for a missing child model.

        Returns:
            This relation with the requested default configuration.
        """
        self._default_attributes = (
            None if default_attributes is None else dict(default_attributes)
        )
        return self

    def _default_or_related(
        self,
        related: RelatedT | None,
    ) -> RelatedT | None:
        """Create the configured transient model only when no row exists.

        Args:
            related: Persisted child found for this relation, if any.

        Returns:
            The persisted child or an unsaved configured default.
        """
        if related is not None or self._default_attributes is None:
            return related
        return self._new_related_model(self._default_attributes)

    def resolve(self) -> RelatedT | None:
        """Synchronously load the first matching child.

        Returns:
            The related child or ``None`` when no parent key or row exists.
        """
        if getattr(self._parent, self._owner_key) is None:
            return self._default_or_related(None)
        service = DB.resolve_service()
        alias, key = self._association_values(service)
        cached, result = self._cached_eager_result(service, alias, key)
        if cached:
            return self._default_or_related(cast("RelatedT | None", result))
        return self._default_or_related(self.query().first())

    async def resolve_async(self) -> RelatedT | None:
        """Asynchronously load the first matching child.

        Returns:
            The related child or ``None`` when no parent key or row exists.
        """
        if getattr(self._parent, self._owner_key) is None:
            return self._default_or_related(None)
        service = DB.resolve_service()
        alias, key = self._association_values(service)
        cached, result = self._cached_eager_result(service, alias, key)
        if cached:
            return self._default_or_related(cast("RelatedT | None", result))
        return self._default_or_related(await self.query().first_async())

    def remember_eager_results(
        self,
        service: DatabaseService,
        alias: str,
        owner_key: object,
        related: tuple[object, ...],
    ) -> None:
        """Cache the first matching child for this one-to-one relation.

        Args:
            service: Database service that performed the target query.
            alias: Trusted parent discriminator used by the query.
            owner_key: Parent key used by the query.
            related: Matching children in database result order.
        """
        result = related[0] if related else None
        self._store_eager_result(service, alias, owner_key, result)
        if self._chaperone and result is not None:
            self._remember_chaperoned_parent(
                service,
                alias,
                owner_key,
                result,
            )


class MorphManyRelation[RelatedT](_MorphOneOrManyRelation[RelatedT]):
    """Resolve a model collection for one polymorphic parent.

    Database access occurs only through explicit query and resolution methods.
    """

    def resolve(self) -> ModelCollection[RelatedT]:
        """Synchronously load every matching child through the ORM.

        Returns:
            Related models in query order, or an empty collection for a
            parent without a key.
        """
        if getattr(self._parent, self._owner_key) is None:
            return ModelCollection(())
        service = DB.resolve_service()
        target = self.target_for_eager_loading(service)
        if target is None:
            return ModelCollection(())
        alias, key = target
        cached, result = self._cached_eager_result(service, alias, key)
        if cached:
            return cast("ModelCollection[RelatedT]", result)
        return self.query().get()

    async def resolve_async(self) -> ModelCollection[RelatedT]:
        """Asynchronously load every matching child through the ORM.

        Returns:
            Related models in query order, or an empty collection for a
            parent without a key.
        """
        if getattr(self._parent, self._owner_key) is None:
            return ModelCollection(())
        service = DB.resolve_service()
        target = self.target_for_eager_loading(service)
        if target is None:
            return ModelCollection(())
        alias, key = target
        cached, result = self._cached_eager_result(service, alias, key)
        if cached:
            return cast("ModelCollection[RelatedT]", result)
        return await self.query().get_async()

    def create_many(
        self,
        records: Iterable[Mapping[str, object]],
    ) -> ModelCollection[RelatedT]:
        """Persist several children attached to this polymorphic owner.

        Args:
            records: Finite sequence of mass-assignable child attributes.

        Returns:
            Persisted children in input order.

        Raises:
            DatabaseConfigurationError: If the owner lacks a trusted alias.
            DatabaseQueryError: If the owner has no mapped key value.
            DatabaseTransactionError: If any child write fails.
        """
        service = DB.resolve_service()
        model_type = cast("type[_MorphModel[RelatedT]]", self._related_model)
        created: list[RelatedT] = []
        with service.transaction(model_type.connection):
            for attributes in records:
                model = self._new_related_model(attributes)
                self._set_association(model, service)
                cast("_MorphModel[RelatedT]", model).save_or_fail()
                created.append(model)
        return ModelCollection(created)

    async def create_many_async(
        self,
        records: Iterable[Mapping[str, object]],
    ) -> ModelCollection[RelatedT]:
        """Asynchronously persist several children in one transaction.

        Args:
            records: Finite sequence of mass-assignable child attributes.

        Returns:
            Persisted children in input order.

        Raises:
            DatabaseConfigurationError: If the owner lacks a trusted alias.
            DatabaseQueryError: If the owner has no mapped key value.
            DatabaseTransactionError: If any child write fails.
        """
        service = DB.resolve_service()
        model_type = cast("type[_MorphModel[RelatedT]]", self._related_model)
        created: list[RelatedT] = []
        async with service.transaction_async(model_type.connection):
            for attributes in records:
                model = self._new_related_model(attributes)
                self._set_association(model, service)
                await cast(
                    "_MorphModel[RelatedT]",
                    model,
                ).save_or_fail_async()
                created.append(model)
        return ModelCollection(created)

    def save_many(
        self,
        models: Iterable[RelatedT],
    ) -> ModelCollection[RelatedT]:
        """Associate and persist several existing children atomically.

        Args:
            models: Finite sequence of child instances to associate.

        Returns:
            Persisted children in input order.

        Raises:
            DatabaseConfigurationError: If an item has the wrong model type.
            DatabaseQueryError: If the owner has no mapped key value.
            DatabaseTransactionError: If any child write fails.
        """
        service = DB.resolve_service()
        model_type = cast("type[_MorphModel[RelatedT]]", self._related_model)
        saved: list[RelatedT] = []
        with service.transaction(model_type.connection):
            for model in models:
                self._set_association(model, service)
                cast("_MorphModel[RelatedT]", model).save_or_fail()
                saved.append(model)
        return ModelCollection(saved)

    async def save_many_async(
        self,
        models: Iterable[RelatedT],
    ) -> ModelCollection[RelatedT]:
        """Asynchronously associate and persist existing child instances.

        Args:
            models: Finite sequence of child instances to associate.

        Returns:
            Persisted children in input order.

        Raises:
            DatabaseConfigurationError: If an item has the wrong model type.
            DatabaseQueryError: If the owner has no mapped key value.
            DatabaseTransactionError: If any child write fails.
        """
        service = DB.resolve_service()
        model_type = cast("type[_MorphModel[RelatedT]]", self._related_model)
        saved: list[RelatedT] = []
        async with service.transaction_async(model_type.connection):
            for model in models:
                self._set_association(model, service)
                await cast(
                    "_MorphModel[RelatedT]",
                    model,
                ).save_or_fail_async()
                saved.append(model)
        return ModelCollection(saved)

    def remember_eager_results(
        self,
        service: DatabaseService,
        alias: str,
        owner_key: object,
        related: tuple[object, ...],
    ) -> None:
        """Cache every matching child for this one-to-many relation.

        Args:
            service: Database service that performed the target query.
            alias: Trusted parent discriminator used by the query.
            owner_key: Parent key used by the query.
            related: Matching children in database result order.
        """
        related_models = cast("tuple[RelatedT, ...]", related)
        self._store_eager_result(
            service,
            alias,
            owner_key,
            ModelCollection(related_models),
        )
        if self._chaperone:
            for related_model in related_models:
                self._remember_chaperoned_parent(
                    service,
                    alias,
                    owner_key,
                    related_model,
                )


def morph_one[RelatedT](
    related_model: type[RelatedT],
    *,
    type_column: str,
    foreign_key: str,
    owner_key: str = "id",
    default: Mapping[str, object] | None = None,
    chaperone: bool = False,
) -> MorphOne[RelatedT]:
    """Declare an explicit one-to-one relation to a polymorphic child.

    Args:
        related_model: Mapped child class storing the type and owner key.
        type_column: Child-model discriminator attribute.
        foreign_key: Child-model key attribute referencing the owner.
        owner_key: Mapped parent attribute selected by that key.
        default: Optional mass-assignable values for a missing child.
        chaperone: Whether eager loads populate a matching child MorphTo cache.

    Returns:
        A descriptor exposing explicit query, resolve, create, and save APIs.

    Raises:
        DatabaseConfigurationError: If a model or mapped field is invalid.
        ValueError: If relationship attribute names are invalid.
    """
    _validate_relationship(
        related_model,
        type_column,
        foreign_key,
        owner_key,
    )
    return MorphOne(
        related_model,
        type_column,
        foreign_key,
        owner_key,
        default=default,
        chaperone=chaperone,
    )


def morph_many[RelatedT](
    related_model: type[RelatedT],
    *,
    type_column: str,
    foreign_key: str,
    owner_key: str = "id",
    chaperone: bool = False,
) -> MorphMany[RelatedT]:
    """Declare an explicit one-to-many relation to polymorphic children.

    Args:
        related_model: Mapped child class storing the type and owner key.
        type_column: Child-model discriminator attribute.
        foreign_key: Child-model key attribute referencing the owner.
        owner_key: Mapped parent attribute selected by that key.
        chaperone: Whether eager loads populate a matching child MorphTo cache.

    Returns:
        A descriptor exposing explicit query, resolve, create, and save APIs.

    Raises:
        DatabaseConfigurationError: If a model or mapped field is invalid.
        ValueError: If relationship attribute names are invalid.
    """
    _validate_relationship(
        related_model,
        type_column,
        foreign_key,
        owner_key,
    )
    return MorphMany(
        related_model,
        type_column,
        foreign_key,
        owner_key,
        chaperone=chaperone,
    )


def _validate_relationship(
    related_model: type[object],
    type_column: str,
    foreign_key: str,
    owner_key: str,
) -> None:
    """Validate mapped child attributes before creating a descriptor.

    Args:
        related_model: Child class storing the discriminator and key.
        type_column: Child-model discriminator attribute.
        foreign_key: Child-model key attribute referencing the owner.
        owner_key: Parent attribute selected by that key.

    Raises:
        DatabaseConfigurationError: If the child class or mapped fields are
            invalid.
        ValueError: If a field name is empty or source fields are duplicated.
    """
    names = (type_column, foreign_key, owner_key)
    if any(not _is_non_empty_string(name) for name in names):
        message = "Polymorphic mapped attribute names must not be empty."
        raise ValueError(message)
    if type_column == foreign_key:
        message = "Polymorphic type and foreign-key columns must differ."
        raise ValueError(message)
    if not _is_mapped_model(related_model):
        message = "The polymorphic child must be a mapped model class."
        raise DatabaseConfigurationError(message)
    if not _is_mapped_column(related_model, type_column):
        message = "The polymorphic type attribute must be a mapped column."
        raise DatabaseConfigurationError(message)
    if not _is_mapped_column(related_model, foreign_key):
        message = "The polymorphic foreign key must be a mapped column."
        raise DatabaseConfigurationError(message)


def _is_mapped_model(value: object) -> bool:
    """Return whether a class uses SQLAlchemy and Titanspan model APIs.

    Args:
        value: Runtime value to validate as a mapped class.

    Returns:
        Whether the value is a mapped type with ``query()``.
    """
    return (
        isinstance(value, type)
        and sa_inspect(value, raiseerr=False) is not None
        and callable(getattr(value, "query", None))
    )


def _is_mapped_column(model_type: type[object], name: str) -> bool:
    """Return whether a mapped class exposes a single SQLAlchemy column.

    Args:
        model_type: Mapped class to inspect.
        name: Python attribute name checked against mapped columns.

    Returns:
        Whether the name resolves to exactly one mapped column.
    """
    mapper = sa_inspect(model_type, raiseerr=False)
    if mapper is None or name not in mapper.column_attrs:
        return False
    return len(mapper.column_attrs[name].columns) == 1


def _is_nullable_column(model_type: type[object], name: str) -> bool:
    """Return whether one mapped attribute uses a nullable SQL column.

    Args:
        model_type: Mapped child class.
        name: Mapped attribute whose nullability will be checked.

    Returns:
        Whether its single mapped SQL column accepts null values.

    The relation constructor validates the mapper attribute before use.
    """
    mapper = sa_inspect(model_type)
    column = mapper.column_attrs[name].columns[0]
    return bool(column.nullable)


def _is_non_empty_string(value: object) -> bool:
    """Return whether a relationship name has non-whitespace text.

    Args:
        value: Candidate mapped attribute name.

    Returns:
        Whether the value is a non-empty string after whitespace trimming.
    """
    return isinstance(value, str) and bool(value.strip())


__all__ = [
    "MorphMany",
    "MorphManyRelation",
    "MorphOne",
    "MorphOneRelation",
    "morph_many",
    "morph_one",
]
