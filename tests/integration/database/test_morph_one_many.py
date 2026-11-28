"""Verify polymorphic one-to-one and one-to-many model relations.

The tests exercise explicit sync and async access through application maps.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, cast
from unittest.mock import patch

import anyio
import pytest
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, query_expression, relationship

from titanspan.database import (
    DatabaseConfigurationError,
    DatabaseQueryError,
    DatabaseServiceProvider,
    DatabaseTransactionError,
    Model,
    MorphMany,
    MorphManyRelation,
    MorphOne,
    MorphOneRelation,
    MorphTo,
    assert_query_count,
    assert_query_count_async,
    morph_many,
    morph_one,
    morph_to,
)
from titanspan.facades.database import DB
from titanspan.foundation import Application

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

    from sqlalchemy.sql.elements import ColumnElement

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
_SYNC_RELATION_COUNT = 2
_EXPECTED_MORPH_PARENT_COUNT = 3
_EXPECTED_MORPH_EAGER_QUERY_COUNT = 3
_EXPECTED_MORPH_STREAM_QUERY_COUNT = 3
_EXPECTED_MORPH_BATCH_SIZE = 2
_EXPECTED_MORPH_BATCH_TOTAL = 8
_EXPECTED_UPDATED_MORPH_MANY_COUNT = 2
_EXPECTED_UPDATED_RELATION_SCORE = 4
_EXPECTED_NEW_RELATION_SCORE = 7


class _MorphComment(Model):
    """Represent one child row owned by a post or video.

    Relationship writes set its discriminator and key through mapped fields.
    """

    table = "database_morph_one_many_comments"
    fillable = ("body", "author_id", "score", "is_visible")
    global_scopes: ClassVar[
        Mapping[str, Callable[[], ColumnElement[bool]]]
    ] = {}

    body: Mapped[str]
    score: Mapped[int | None] = mapped_column(nullable=True)
    is_visible: Mapped[bool] = mapped_column(default=True)
    author_id: Mapped[int | None] = mapped_column(
        ForeignKey("database_morph_one_many_authors.id"),
        nullable=True,
    )
    author: Mapped[_MorphAuthor | None] = relationship()
    commentable_type: Mapped[str | None] = mapped_column(nullable=True)
    commentable_id: Mapped[int | None] = mapped_column(nullable=True)
    commentable: ClassVar[MorphTo[_MorphPost | _MorphVideo]]


def _visible_morph_comment_scope() -> ColumnElement[bool]:
    """Return the public-comment predicate used by morph queries.

    Returns:
        A SQLAlchemy predicate excluding hidden comments.
    """
    return _MorphComment.is_visible.is_(True)


_MorphComment.global_scopes = {
    "visible": _visible_morph_comment_scope,
}


class _MorphAuthor(Model):
    """Represent a mapped relation nested below a polymorphic child.

    Nested eager loading and existence filters traverse this ordinary ORM edge.
    """

    table = "database_morph_one_many_authors"
    fillable = ("name",)

    name: Mapped[str]


class _StrictMorphComment(Model):
    """Represent children that cannot clear their polymorphic key columns.

    Required columns exercise safe nullability checks during dissociation.
    """

    table = "database_morph_one_many_strict_comments"
    fillable = ("body", "commentable_type", "commentable_id")

    body: Mapped[str]
    commentable_type: Mapped[str]
    commentable_id: Mapped[int]


class _StrictMorphCommentId(Model):
    """Represent children whose foreign key cannot be cleared.

    This fixture complements the required-discriminator schema above.
    """

    table = "database_morph_one_many_strict_comment_ids"
    fillable = ("body", "commentable_type", "commentable_id")

    body: Mapped[str]
    commentable_type: Mapped[str | None] = mapped_column(nullable=True)
    commentable_id: Mapped[int]


class _MorphPost(Model):
    """Represent one parent model in a polymorphic relation.

    The post and video tables intentionally share their integer identities.
    """

    table = "database_morph_one_many_posts"
    fillable = ("title",)

    title: Mapped[str]
    public_key: Mapped[int | None] = mapped_column(nullable=True)
    comments: ClassVar[MorphMany[_MorphComment]] = morph_many(
        _MorphComment,
        type_column="commentable_type",
        foreign_key="commentable_id",
    )
    chaperoned_comments: ClassVar[MorphMany[_MorphComment]] = morph_many(
        _MorphComment,
        type_column="commentable_type",
        foreign_key="commentable_id",
        chaperone=True,
    )
    chaperoned_featured_comment: ClassVar[MorphOne[_MorphComment]] = morph_one(
        _MorphComment,
        type_column="commentable_type",
        foreign_key="commentable_id",
        chaperone=True,
    )
    featured_comment: ClassVar[MorphOne[_MorphComment]] = morph_one(
        _MorphComment,
        type_column="commentable_type",
        foreign_key="commentable_id",
    )
    keyed_comments: ClassVar[MorphMany[_MorphComment]] = morph_many(
        _MorphComment,
        type_column="commentable_type",
        foreign_key="commentable_id",
        owner_key="public_key",
    )
    comments_count: Mapped[int | None] = query_expression()
    comments_exist: Mapped[bool | None] = query_expression()
    comments_sum: Mapped[int | None] = query_expression()
    comments_avg: Mapped[float | None] = query_expression()
    comments_min: Mapped[int | None] = query_expression()
    comments_max: Mapped[int | None] = query_expression()
    strict_comments: ClassVar[MorphMany[_StrictMorphComment]] = morph_many(
        _StrictMorphComment,
        type_column="commentable_type",
        foreign_key="commentable_id",
    )
    strict_chaperoned_comments: ClassVar[MorphMany[_StrictMorphComment]] = (
        morph_many(
            _StrictMorphComment,
            type_column="commentable_type",
            foreign_key="commentable_id",
            chaperone=True,
        )
    )
    strict_id_comments: ClassVar[MorphMany[_StrictMorphCommentId]] = morph_many(
        _StrictMorphCommentId,
        type_column="commentable_type",
        foreign_key="commentable_id",
    )


class _MorphVideo(Model):
    """Represent a different parent type using the shared comment table.

    Matching parent IDs verify that discriminator filters remain active.
    """

    table = "database_morph_one_many_videos"
    fillable = ("title",)

    title: Mapped[str]
    comments: ClassVar[MorphMany[_MorphComment]] = morph_many(
        _MorphComment,
        type_column="commentable_type",
        foreign_key="commentable_id",
    )
    chaperoned_comments: ClassVar[MorphMany[_MorphComment]] = morph_many(
        _MorphComment,
        type_column="commentable_type",
        foreign_key="commentable_id",
        chaperone=True,
    )


_commentable = morph_to(
    _MorphPost,
    _MorphVideo,
    type_column="commentable_type",
    foreign_key="commentable_id",
)
_commentable.__set_name__(_MorphComment, "commentable")
_MorphComment.commentable = _commentable


class _MorphPostReference(Model):
    """Represent a mapped path that continues through a morph relation.

    Its relationship graph exercises nested correlated predicates.
    """

    table = "database_morph_one_many_references"
    fillable = ("post_id",)

    post_id: Mapped[int] = mapped_column(
        ForeignKey("database_morph_one_many_posts.id"),
    )
    post: Mapped[_MorphPost] = relationship()


class _MorphPostWithDefault(Model):
    """Represent a parent whose missing one-to-one child has a default.

    The default remains transient until the relation explicitly creates a row.
    """

    table = "database_morph_one_many_default_posts"
    fillable = ("title",)

    title: Mapped[str]
    featured_comment: ClassVar[MorphOne[_MorphComment]] = morph_one(
        _MorphComment,
        type_column="commentable_type",
        foreign_key="commentable_id",
        default={"body": "Guest comment"},
    )


@pytest.fixture
def application(tmp_path: Path) -> Application:
    """Create an isolated app with a trusted parent-type map.

    Args:
        tmp_path: Temporary root provided by Pytest.

    Returns:
        An unopened application configured for SQLite.
    """
    return Application(
        base_path=tmp_path,
        config={
            "database": {
                "default": "sqlite",
                "connections": {
                    "sqlite": {
                        "driver": "sqlite",
                        "database": "database/morph_one_many.sqlite",
                    },
                },
                "morph_map": {
                    "post": _MorphPost,
                    "post_default": _MorphPostWithDefault,
                    "video": _MorphVideo,
                },
            },
        },
        service_providers=(DatabaseServiceProvider(),),
    )


async def test_morph_many_and_one_query_and_persist_associations(
    application: Application,
) -> None:
    """Filter by both owner key and trusted type and persist related rows.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_schema()
        unsaved = _MorphPost(title="Unsaved")
        assert len(await unsaved.comments.resolve_async()) == 0
        assert await unsaved.featured_comment.resolve_async() is None

        post = await _MorphPost.create_async({"title": "Post"})
        video = await _MorphVideo.create_async({"title": "Video"})
        assert post.id == video.id

        first = await post.comments.create_async(
            {
                "body": "first",
                "commentable_id": video.id,
                "commentable_type": "video",
            },
        )
        second = _MorphComment().fill({"body": "second"})
        await post.comments.save_async(second)
        await video.comments.create_async({"body": "video comment"})

        post_comments = await post.comments.resolve_async()
        video_comments = await video.comments.resolve_async()
        featured = await post.featured_comment.resolve_async()

        assert post_comments.model_keys() == (first.id, second.id)
        assert len(video_comments) == 1
        assert video_comments[0].body == "video comment"
        assert featured is not None
        assert featured.id == first.id
        assert first.commentable_type == "post"
        assert first.commentable_id == post.id

        post.comments.dissociate(second)
        assert second.commentable_type is None
        assert second.commentable_id is None
        await second.save_async()
        assert len(await post.comments.resolve_async()) == 1

        with pytest.raises(DatabaseQueryError, match="does not belong"):
            post.comments.dissociate(video_comments[0])

        wrong_child = cast(
            "_MorphComment",
            _MorphVideo(title="wrong model"),
        )
        with pytest.raises(
            DatabaseConfigurationError,
            match="incompatible model type",
        ):
            post.comments.dissociate(wrong_child)

        post.comments.dissociate(first)
        await first.save_async()
        assert await post.featured_comment.resolve_async() is None


async def test_morph_one_returns_transient_default_models(
    application: Application,
) -> None:
    """Return configured defaults without persisting or associating them.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_schema()
        post = await _MorphPostWithDefault.create_async({"title": "Post"})
        default = await post.featured_comment.resolve_async()
        assert default is not None
        assert default.body == "Guest comment"
        assert not default.exists
        assert default.commentable_type is None
        assert default.commentable_id is None
        assert (
            await DB.table("database_morph_one_many_comments").count_async()
            == 0
        )

        created = await post.featured_comment.create_async({"body": "Saved"})
        resolved = await post.featured_comment.resolve_async()
        assert resolved is not None
        assert resolved.id == created.id
        assert resolved.body == "Saved"

        sync_post = await _MorphPostWithDefault.create_async(
            {"title": "Sync post"},
        )
        sync_default = await anyio.to_thread.run_sync(
            _resolve_sync_default_morph_one,
            sync_post.id,
        )
        assert sync_default == ("Guest comment", False)


def _resolve_sync_default_morph_one(
    post_id: int,
) -> tuple[str, bool]:
    """Resolve a transient default using synchronous model APIs.

    Args:
        post_id: Persisted parent used by the worker-thread query.

    Returns:
        Default body and persistence state.
    """
    post = _MorphPostWithDefault.query().where("id", post_id).first_or_fail()
    default = post.featured_comment.resolve()
    assert default is not None
    return default.body, default.exists


async def test_morph_many_create_and_save_batches_are_atomic(
    application: Application,
) -> None:
    """Persist related child batches through sync and async APIs.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_schema()
        post = await _MorphPost.create_async({"title": "Post"})
        created = await post.comments.create_many_async(
            ({"body": "async one"}, {"body": "async two"}),
        )
        assert [comment.body for comment in created] == [
            "async one",
            "async two",
        ]
        assert all(comment.commentable_type == "post" for comment in created)
        assert all(comment.commentable_id == post.id for comment in created)

        saved = (
            _MorphComment().fill({"body": "saved one"}),
            _MorphComment().fill({"body": "saved two"}),
        )
        saved_results = await post.comments.save_many_async(saved)
        assert saved_results.model_keys() == tuple(
            comment.id for comment in saved
        )
        assert all(comment.commentable_type == "post" for comment in saved)
        assert all(comment.commentable_id == post.id for comment in saved)

        sync_created, sync_saved, sync_count = await anyio.to_thread.run_sync(
            _create_sync_morph_many_batches,
            post.id,
        )
        assert len(sync_created) == _EXPECTED_MORPH_BATCH_SIZE
        assert len(sync_saved) == _EXPECTED_MORPH_BATCH_SIZE
        assert sync_count == _EXPECTED_MORPH_BATCH_TOTAL

        with pytest.raises(DatabaseTransactionError):
            await post.comments.create_many_async(
                ({"body": "rolled back"}, {}),
            )
        with pytest.raises(DatabaseTransactionError):
            await post.comments.save_many_async(
                (
                    _MorphComment().fill({"body": "rolled back save"}),
                    _MorphComment(),
                ),
            )
        assert (
            await post.comments.query().count_async()
            == _EXPECTED_MORPH_BATCH_TOTAL
        )


def _create_sync_morph_many_batches(
    post_id: int,
) -> tuple[
    tuple[object | None, ...],
    tuple[object | None, ...],
    int,
]:
    """Exercise sync create-many and save-many on a persisted owner.

    Args:
        post_id: Persisted owner used by the worker-thread sync query.

    Returns:
        Created and saved identifiers, and the rows remaining after rollbacks.
    """
    post = _MorphPost.query().where("id", post_id).first_or_fail()
    created = post.comments.create_many(
        ({"body": "sync one"}, {"body": "sync two"}),
    )
    saved = (
        _MorphComment().fill({"body": "sync saved one"}),
        _MorphComment().fill({"body": "sync saved two"}),
    )
    saved_results = post.comments.save_many(saved)
    with pytest.raises(DatabaseTransactionError):
        post.comments.create_many(({"body": "rolled back"}, {}))
    with pytest.raises(DatabaseTransactionError):
        post.comments.save_many(
            (
                _MorphComment().fill({"body": "rolled back save"}),
                _MorphComment(),
            ),
        )
    return (
        created.model_keys(),
        saved_results.model_keys(),
        post.comments.query().count(),
    )


async def test_morph_one_many_eager_loading_batches_parent_relations(
    application: Application,
) -> None:
    """Eager-load MorphOne and MorphMany results for each parent batch.

    Args:
        application: Isolated SQLite application for the test.
    """
    async with application:
        await _create_schema()
        first_post = await _MorphPost.create_async({"title": "First"})
        second_post = await _MorphPost.create_async({"title": "Second"})
        await _MorphPost.create_async({"title": "Empty"})
        video = await _MorphVideo.create_async({"title": "Video"})
        first_comment = await first_post.comments.create_async(
            {"body": "first"},
        )
        second_comment = await second_post.comments.create_async(
            {"body": "second"},
        )
        await video.comments.create_async({"body": "video"})

        async with assert_query_count_async(
            _EXPECTED_MORPH_EAGER_QUERY_COUNT,
        ):
            posts = await (
                _MorphPost.query()
                .select("title")
                .with_("comments", "featured_comment")
                .order_by("id")
                .get_async()
            )
            comments = [await post.comments.resolve_async() for post in posts]
            featured = [
                await post.featured_comment.resolve_async() for post in posts
            ]

        assert [items.model_keys() for items in comments] == [
            (first_comment.id,),
            (second_comment.id,),
            (),
        ]
        assert [item.id if item is not None else None for item in featured] == [
            first_comment.id,
            second_comment.id,
            None,
        ]

        async with assert_query_count_async(2):
            video_model = await (
                _MorphVideo.query().with_("comments").first_or_fail_async()
            )
            video_comments = await video_model.comments.resolve_async()
        assert [item.body for item in video_comments] == ["video"]

        async with (
            assert_query_count_async(_EXPECTED_MORPH_STREAM_QUERY_COUNT),
            _MorphPost.query()
            .with_("comments")
            .order_by("id")
            .stream_async(batch_size=2) as stream,
        ):
            streamed_posts = [post async for post in stream]
            streamed_comments = [
                await post.comments.resolve_async() for post in streamed_posts
            ]
        assert [items.model_keys() for items in streamed_comments] == [
            (first_comment.id,),
            (second_comment.id,),
            (),
        ]

        async with assert_query_count_async(2):
            await posts[0].comments.create_async({"body": "new"})
            refreshed_comments = await posts[0].comments.resolve_async()
        assert len(refreshed_comments) == _EXPECTED_UPDATED_MORPH_MANY_COUNT

        sync_results = await anyio.to_thread.run_sync(
            _load_sync_morph_eager_relations,
        )
        assert sync_results == ((2, 1, 0), (2, 1, 0))


async def test_morph_many_chaperone_eager_loads_inverse_without_queries(
    application: Application,
) -> None:
    """Hydrate polymorphic child inverses from their loaded parents.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_schema()
        post = await _MorphPost.create_async({"title": "Post"})
        comment = await post.chaperoned_comments.create_async(
            {"body": "Post comment"},
        )
        video = await _MorphVideo.create_async({"title": "Video"})
        video_comment = await video.chaperoned_comments.create_async(
            {"body": "Video comment"},
        )

        async with assert_query_count_async(3):
            loaded_post = await (
                _MorphPost.query()
                .select("title")
                .with_("chaperoned_comments", "chaperoned_featured_comment")
                .first_or_fail_async()
            )
            loaded_comments = await (
                loaded_post.chaperoned_comments.resolve_async()
            )
            inverse = await loaded_comments[0].commentable.resolve_async()

        assert loaded_comments[0].id == comment.id
        assert inverse is loaded_post

        async with assert_query_count_async(2):
            loaded_video = await (
                _MorphVideo.query()
                .with_("chaperoned_comments")
                .first_or_fail_async()
            )
            video_comments = await (
                loaded_video.chaperoned_comments.resolve_async()
            )
            video_inverse = await video_comments[0].commentable.resolve_async()
        assert video_comments[0].id == video_comment.id
        assert video_inverse is loaded_video

        result = await anyio.to_thread.run_sync(
            _load_sync_chaperoned_inverse,
            post.id,
        )
        assert result == (comment.id, True)


def _load_sync_chaperoned_inverse(parent_id: int) -> tuple[int, bool]:
    """Verify synchronous chaperone hydration uses the loaded parent object.

    Args:
        parent_id: Persisted parent identifier loaded by the async test.

    Returns:
        The related child identifier and whether its inverse uses that parent.
    """
    with assert_query_count(2):
        parent = (
            _MorphPost.query()
            .with_("chaperoned_comments")
            .find(
                parent_id,
            )
        )
        assert parent is not None
        children = parent.chaperoned_comments.resolve()
        inverse = children[0].commentable.resolve()
    return children[0].id, inverse is parent


async def test_morph_chaperone_requires_a_matching_inverse(
    application: Application,
) -> None:
    """Reject opt-in chaperoning when the child has no MorphTo inverse.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_schema()
        await DB.statement_async(
            "CREATE TABLE database_morph_one_many_strict_comments ("
            "id INTEGER PRIMARY KEY, body TEXT NOT NULL, "
            "commentable_type TEXT NOT NULL, "
            "commentable_id INTEGER NOT NULL, created_at TIMESTAMP, "
            "updated_at TIMESTAMP)"
        )
        post = await _MorphPost.create_async({"title": "Post"})
        await post.strict_chaperoned_comments.create_async(
            {"body": "No inverse"},
        )

        with pytest.raises(
            DatabaseConfigurationError,
            match="exactly one matching MorphTo inverse",
        ):
            await (
                _MorphPost.query()
                .with_("strict_chaperoned_comments")
                .get_async()
            )


async def test_morph_one_many_existence_predicates_and_scopes(
    application: Application,
) -> None:
    """Filter morph owners while respecting child visibility scopes.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        fixture = await _seed_morph_existence_fixture()
        matched_post, _, empty_post, _, matching_comment = fixture
        matched = (
            await _MorphPost.query()
            .where_has(
                "comments",
                lambda query: query.where("body", "match"),
            )
            .get_async()
        )
        missing = (
            await _MorphPost.query()
            .where_doesnt_have(
                "comments",
            )
            .get_async()
        )
        related = (
            await _MorphPost.query()
            .where_relation(
                "comments",
                "body",
                "match",
            )
            .get_async()
        )
        assert matched.model_keys() == (matched_post.id,)
        assert missing.model_keys() == (empty_post.id,)
        assert related.model_keys() == (matched_post.id,)

        visible = await (
            _MorphPost.query()
            .with_("comments")
            .where("id", matched_post.id)
            .first_or_fail_async()
        )
        visible_comments = await visible.comments.resolve_async()
        assert [comment.body for comment in visible_comments] == [
            "match",
            "ignore",
        ]

        constrained = (
            await _MorphPost.query()
            .with_where_has(
                "comments",
                lambda query: query.where("body", "match"),
            )
            .get_async()
        )
        assert constrained.model_keys() == (matched_post.id,)
        assert [
            comment.id
            for comment in await constrained[0].comments.resolve_async()
        ] == [matching_comment.id]

        sync_results = await anyio.to_thread.run_sync(
            _load_sync_morph_existence_queries,
        )
        assert sync_results == (
            (matched_post.id,),
            (empty_post.id,),
            (matched_post.id,),
            (matching_comment.id,),
        )


async def test_morph_one_many_nested_existence_and_eager_loading(
    application: Application,
) -> None:
    """Traverse mapped child edges and mapped prefixes around morph paths.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        fixture = await _seed_morph_existence_fixture()
        matched_post = fixture[0]
        author = fixture[3]
        matching_comment = fixture[4]
        reference = await _MorphPostReference.create_async(
            {"post_id": matched_post.id},
        )
        nested_references = (
            await _MorphPostReference.query()
            .where_has(
                "post.comments.author",
                lambda query: query.where("name", author.name),
            )
            .get_async()
        )
        assert nested_references.model_keys() == (reference.id,)

        nested = await (
            _MorphPost.query()
            .with_("comments.author")
            .where("id", matched_post.id)
            .get_async()
        )
        async with assert_query_count_async(0):
            nested_comments = await nested[0].comments.resolve_async()
            assert nested_comments[0].author is not None
            assert nested_comments[0].author.name == author.name
        assert nested_comments[0].id == matching_comment.id

        nested_matches = (
            await _MorphPost.query()
            .where_has(
                "comments.author",
                lambda query: query.where("name", author.name),
            )
            .get_async()
        )
        assert nested_matches.model_keys() == (matched_post.id,)
        nested_constrained = (
            await _MorphPost.query()
            .with_where_has(
                "comments.author",
                lambda query: query.where("name", author.name),
            )
            .get_async()
        )
        assert nested_constrained.model_keys() == (matched_post.id,)
        constrained_comments = await nested_constrained[
            0
        ].comments.resolve_async()
        assert constrained_comments[0].author is not None
        assert constrained_comments[0].author.name == author.name


async def test_morph_one_many_relationship_aggregates(
    application: Application,
) -> None:
    """Load all supported direct morph aggregates and deferred counts.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _seed_morph_existence_fixture()
        aggregates = await (
            _MorphPost.query()
            .with_count("comments")
            .with_exists("comments", attribute="comments_exist")
            .with_sum("comments", "score", attribute="comments_sum")
            .with_avg("comments", "score", attribute="comments_avg")
            .with_min("comments", "score", attribute="comments_min")
            .with_max("comments", "score", attribute="comments_max")
            .order_by("id")
            .get_async()
        )
        assert [post.comments_count for post in aggregates] == [2, 1, 0]
        assert [post.comments_exist for post in aggregates] == [
            True,
            True,
            False,
        ]
        assert [post.comments_sum for post in aggregates] == [15, 20, None]
        assert [post.comments_avg for post in aggregates] == [7.5, 20.0, None]
        assert [post.comments_min for post in aggregates] == [5, 20, None]
        assert [post.comments_max for post in aggregates] == [10, 20, None]

        deferred = await _MorphPost.query().get_async()
        await deferred.load_aggregate_async(
            "comments",
            "count",
            attribute="comments_count",
        )
        assert [post.comments_count for post in deferred] == [2, 1, 0]


async def test_morph_relationship_queries_reject_invalid_paths(
    application: Application,
) -> None:
    """Reject malformed morph paths and unmapped aggregate columns.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        with pytest.raises(DatabaseQueryError, match="not mapped"):
            _MorphPost.query().where_has("")
        with pytest.raises(DatabaseQueryError, match="not mapped"):
            _MorphPost.query().where_has("missing")
        with pytest.raises(DatabaseQueryError, match="not mapped"):
            _MorphPost.query().with_where(
                "comments.missing",
                lambda query: query,
            )
        with pytest.raises(DatabaseQueryError, match="Aggregate column"):
            _MorphPost.query().with_sum(
                "comments",
                "missing",
                attribute="comments_sum",
            )


async def test_morph_relations_support_sync_access_and_unsaved_guards(
    application: Application,
) -> None:
    """Use sync relation operations and reject missing owner identities.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_schema()
        post = await _MorphPost.create_async({"title": "Post"})
        comment = await anyio.to_thread.run_sync(
            _create_sync_comment,
            post.id,
        )
        assert comment.commentable_type == "post"
        assert comment.commentable_id == post.id

        loaded = await anyio.to_thread.run_sync(
            _resolve_sync_comment,
            post.id,
        )
        assert loaded.id == comment.id

        unsaved = _MorphPost(title="Unsaved")
        with pytest.raises(DatabaseQueryError, match="non-null owner key"):
            unsaved.comments.create({"body": "rejected"})

        # Simulate untyped runtime input to cover the relation's type guard.
        wrong_child = cast(
            "_MorphComment",
            _MorphVideo(title="wrong model"),
        )
        with pytest.raises(
            DatabaseConfigurationError,
            match="incompatible model type",
        ):
            post.comments.save(wrong_child)


async def test_morph_many_sync_persistence_helpers_stay_parent_scoped(
    application: Application,
) -> None:
    """Find, create, and update children within one polymorphic owner.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_schema()
        post = await _MorphPost.create_async({"title": "Post"})
        other_post = await _MorphPost.create_async({"title": "Other"})
        video = await _MorphVideo.create_async({"title": "Video"})

        def create_pending() -> _MorphComment:
            """Build a transient child through the sync relation helper.

            Returns:
                An unsaved child with the post's trusted relation keys.
            """
            return post.comments.first_or_new(
                {"body": "shared"},
                {"score": 1},
            )

        pending = await anyio.to_thread.run_sync(create_pending)
        assert not pending.exists
        assert pending.commentable_type == "post"
        assert pending.commentable_id == post.id
        assert pending.score == 1

        def persist_and_update() -> tuple[
            _MorphComment,
            _MorphComment,
            _MorphComment,
        ]:
            """Exercise synchronous create, lookup, and update semantics.

            Returns:
                The created comment, updated row, and newly created row.
            """
            created = post.comments.first_or_create(
                {"body": "shared"},
                {"score": 2},
            )
            repeated = post.comments.first_or_create(
                {"body": "shared"},
                {"score": 3},
            )
            updated = post.comments.update_or_create(
                {"body": "shared"},
                {"score": 4},
            )
            created_by_update_or_create = post.comments.update_or_create(
                {"body": "created by update"},
                {"score": 7},
            )
            assert repeated.id == created.id
            return created, updated, created_by_update_or_create

        created, updated, created_by_update = await anyio.to_thread.run_sync(
            persist_and_update
        )
        assert updated.id == created.id
        assert updated.score == _EXPECTED_UPDATED_RELATION_SCORE
        assert created_by_update.score == _EXPECTED_NEW_RELATION_SCORE
        assert created_by_update.commentable_id == post.id

        other = await other_post.comments.first_or_create_async(
            {"body": "shared"},
            {"score": 5},
        )
        video_comment = await video.comments.first_or_create_async(
            {"body": "shared"},
            {"score": 6},
        )
        assert other.id != created.id
        assert video_comment.id != created.id
        assert other.commentable_id == other_post.id
        assert video_comment.commentable_type == "video"


async def test_morph_many_async_persistence_helpers_stay_parent_scoped(
    application: Application,
) -> None:
    """Use async scoped find, create, and update relation helpers.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_schema()
        post = await _MorphPost.create_async({"title": "Post"})
        other_post = await _MorphPost.create_async({"title": "Other"})

        pending = await post.comments.first_or_new_async(
            {"body": "shared"},
            {"score": 1},
        )
        assert not pending.exists
        assert pending.commentable_type == "post"
        assert pending.commentable_id == post.id

        created = await post.comments.first_or_create_async(
            {"body": "shared"},
            {"score": 2},
        )
        repeated = await post.comments.first_or_create_async(
            {"body": "shared"},
            {"score": 3},
        )
        updated = await post.comments.update_or_create_async(
            {"body": "shared"},
            {"score": 4},
        )
        other = await other_post.comments.first_or_create_async(
            {"body": "shared"},
            {"score": 5},
        )
        created_by_update_or_create = (
            await post.comments.update_or_create_async(
                {"body": "created by update"},
                {"score": 7},
            )
        )

        assert repeated.id == created.id
        assert updated.id == created.id
        assert updated.score == _EXPECTED_UPDATED_RELATION_SCORE
        assert other.id != created.id
        assert other.commentable_id == other_post.id
        assert created_by_update_or_create.score == _EXPECTED_NEW_RELATION_SCORE
        assert created_by_update_or_create.commentable_id == post.id


async def test_morph_first_or_create_recovers_only_scoped_unique_conflicts(
    application: Application,
) -> None:
    """Recover stale unique lookups only for the same polymorphic owner.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_schema()
        await DB.statement_async(
            "CREATE UNIQUE INDEX database_morph_comments_unique_body "
            "ON database_morph_one_many_comments (body)"
        )
        post = await _MorphPost.create_async({"title": "Post"})
        other_post = await _MorphPost.create_async({"title": "Other"})
        existing = await post.comments.create_async({"body": "shared"})

        def transient_duplicate(owner: _MorphPost) -> _MorphComment:
            """Build an unsaved child after a simulated stale lookup.

            Args:
                owner: Parent that would own the concurrently inserted child.

            Returns:
                A transient comment with trusted owner keys.
            """
            model = _MorphComment().fill({"body": "shared"})
            alias = DB.resolve_service().morph_alias_for(type(owner))
            assert alias is not None
            model.commentable_type = alias
            model.commentable_id = owner.id
            return model

        def recover_sync_conflict(owner: _MorphPost) -> _MorphComment:
            """Create one row synchronously after a stale matching read.

            Args:
                owner: Parent whose unique row is being requested.

            Returns:
                The row recovered inside the same owner's relation.
            """

            def stale_sync_lookup(
                _relation: MorphManyRelation[_MorphComment],
                _attributes: Mapping[str, object],
                _values: Mapping[str, object] | None = None,
            ) -> _MorphComment:
                """Supply a transient model after a concurrent lookup miss.

                Args:
                    _relation: Relation whose normal lookup was stale.
                    _attributes: Search constraints already confirmed absent.
                    _values: Extra values that would have been assigned.

                Returns:
                    A new child that collides with the committed unique row.
                """
                return transient_duplicate(owner)

            with patch.object(
                MorphManyRelation,
                "first_or_new",
                stale_sync_lookup,
            ):
                return owner.comments.first_or_create({"body": "shared"})

        async def recover_async_conflict(
            owner: _MorphPost,
        ) -> _MorphComment:
            """Create one row asynchronously after a stale matching read.

            Args:
                owner: Parent whose unique row is being requested.

            Returns:
                The row recovered inside the same owner's relation.
            """

            async def stale_async_lookup(
                _relation: MorphManyRelation[_MorphComment],
                _attributes: Mapping[str, object],
                _values: Mapping[str, object] | None = None,
            ) -> _MorphComment:
                """Supply a transient model after an async lookup misses.

                Args:
                    _relation: Relation whose normal lookup was stale.
                    _attributes: Search constraints already confirmed absent.
                    _values: Extra values that would have been assigned.

                Returns:
                    A new child that collides with the committed unique row.
                """
                return transient_duplicate(owner)

            with patch.object(
                MorphManyRelation,
                "first_or_new_async",
                stale_async_lookup,
            ):
                return await owner.comments.first_or_create_async(
                    {"body": "shared"}
                )

        def fail_sync_non_unique(owner: _MorphPost) -> _MorphComment:
            """Propagate a missing-required-column write failure.

            Args:
                owner: Parent whose child insert fails schema validation.

            Returns:
                This function never returns because the insert must fail.
            """
            return owner.comments.first_or_create({"score": 3})

        recovered = await anyio.to_thread.run_sync(
            recover_sync_conflict,
            post,
        )
        assert recovered.id == existing.id
        with pytest.raises(DatabaseTransactionError):
            await anyio.to_thread.run_sync(
                recover_sync_conflict,
                other_post,
            )

        async_recovered = await recover_async_conflict(post)
        assert async_recovered.id == existing.id
        with pytest.raises(DatabaseTransactionError):
            await recover_async_conflict(other_post)

        with pytest.raises(DatabaseTransactionError):
            await anyio.to_thread.run_sync(
                fail_sync_non_unique,
                other_post,
            )
        with pytest.raises(DatabaseTransactionError):
            await other_post.comments.first_or_create_async({"score": 3})


async def test_morph_relations_require_a_trusted_owner_alias(
    application: Application,
) -> None:
    """Refuse to create relationships for unregistered parent classes.

    Args:
        application: Isolated SQLite application for this integration test.

    Raises:
        DatabaseConfigurationError: If the parent class has no trusted alias.
    """

    class _UnregisteredPost(Model):
        """Represent a mapped type absent from the application map.

        Its relation declaration must reject this untrusted parent type.
        """

        table = "database_morph_one_many_unregistered"
        fillable = ("title",)

        title: Mapped[str]
        comments: ClassVar[MorphMany[_MorphComment]] = morph_many(
            _MorphComment,
            type_column="commentable_type",
            foreign_key="commentable_id",
        )

    async with application:
        post = _UnregisteredPost(title="Not mapped")
        with pytest.raises(DatabaseConfigurationError, match="trusted morph"):
            post.comments.query()
        with pytest.raises(DatabaseConfigurationError, match="trusted morph"):
            _UnregisteredPost.query().where_has("comments")


async def test_morph_eager_loading_skips_null_owner_keys(
    application: Application,
) -> None:
    """Skip related queries when the configured owner key is null.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_schema()
        await _MorphPost.create_async({"title": "No public key"})
        async with assert_query_count_async(1):
            posts = await (
                _MorphPost.query()
                .select("title")
                .with_("keyed_comments")
                .get_async()
            )
            related = await posts[0].keyed_comments.resolve_async()
        assert len(related) == 0


async def test_morph_eager_cache_is_application_scoped(
    application: Application,
    tmp_path: Path,
) -> None:
    """Discard eager child rows when the active Database app changes.

    Args:
        application: First isolated SQLite application.
        tmp_path: Temporary root for the second app's distinct database.
    """
    async with application:
        await _create_schema()
        post = await _MorphPost.create_async({"title": "First app"})
        await post.comments.create_async({"body": "first app comment"})
        eager_posts = await _MorphPost.query().with_("comments").get_async()
        cached_post = eager_posts[0]
        assert len(await cached_post.comments.resolve_async()) == 1

    second_base_path = tmp_path / "second-app"
    (second_base_path / "routes").mkdir(parents=True)
    second_application = Application(
        base_path=second_base_path,
        config={
            "database": {
                "default": "sqlite",
                "connections": {
                    "sqlite": {
                        "driver": "sqlite",
                        "database": "database/morph_one_many.sqlite",
                    },
                },
                "morph_map": {
                    "post": _MorphPost,
                    "video": _MorphVideo,
                },
            },
        },
        service_providers=(DatabaseServiceProvider(),),
    )
    async with second_application:
        await _create_schema()
        async with assert_query_count_async(1):
            second_app_comments = await cached_post.comments.resolve_async()
        assert len(second_app_comments) == 0


async def test_morph_relations_validate_detachment_and_declarations(
    application: Application,
) -> None:
    """Reject invalid definitions and detachment of required columns.

    Args:
        application: Isolated SQLite application for this integration test.

    Raises:
        DatabaseConfigurationError: If mapped attributes are invalid or a
            required discriminator cannot be cleared.
        ValueError: If relationship attribute names are invalid.
    """
    with pytest.raises(ValueError, match="must not be empty"):
        morph_many(
            _MorphComment,
            type_column=" ",
            foreign_key="commentable_id",
        )
    with pytest.raises(ValueError, match="must differ"):
        morph_one(
            _MorphComment,
            type_column="commentable_id",
            foreign_key="commentable_id",
        )
    with pytest.raises(
        DatabaseConfigurationError,
        match="foreign key must be a mapped column",
    ):
        morph_many(
            _MorphComment,
            type_column="commentable_type",
            foreign_key="missing_id",
        )
    with pytest.raises(DatabaseConfigurationError, match="mapped model"):
        morph_one(
            cast("type[object]", object()),
            type_column="commentable_type",
            foreign_key="commentable_id",
        )
    with pytest.raises(ValueError, match="must not be empty"):
        MorphOneRelation(
            _MorphPost(title="Post"),
            _MorphComment,
            type_column=" ",
            foreign_key="commentable_id",
            owner_key="id",
        )
    with pytest.raises(ValueError, match="must differ"):
        MorphManyRelation(
            _MorphPost(title="Post"),
            _MorphComment,
            type_column="commentable_id",
            foreign_key="commentable_id",
            owner_key="id",
        )
    with pytest.raises(
        DatabaseConfigurationError,
        match="child must be a mapped model",
    ):
        MorphOneRelation(
            _MorphPost(title="Post"),
            cast("type[_MorphComment]", object()),
            type_column="commentable_type",
            foreign_key="commentable_id",
            owner_key="id",
        )
    with pytest.raises(
        DatabaseConfigurationError,
        match="type attribute must be a mapped column",
    ):
        MorphOneRelation(
            _MorphPost(title="Post"),
            _MorphComment,
            type_column="missing_type",
            foreign_key="commentable_id",
            owner_key="id",
        )
    with pytest.raises(
        DatabaseConfigurationError,
        match="foreign key must be a mapped column",
    ):
        MorphOneRelation(
            _MorphPost(title="Post"),
            _MorphComment,
            type_column="commentable_type",
            foreign_key="missing_id",
            owner_key="id",
        )
    with pytest.raises(
        DatabaseConfigurationError,
        match="owner must be a mapped model",
    ):
        MorphOneRelation(
            object(),
            _MorphComment,
            type_column="commentable_type",
            foreign_key="commentable_id",
            owner_key="id",
        )
    with pytest.raises(
        DatabaseConfigurationError,
        match="type attribute must be a mapped column",
    ):
        morph_one(
            _MorphComment,
            type_column="missing_type",
            foreign_key="commentable_id",
        )

    invalid_owner_key = morph_one(
        _MorphComment,
        type_column="commentable_type",
        foreign_key="commentable_id",
        owner_key="missing_id",
    )
    with pytest.raises(
        DatabaseConfigurationError,
        match="owner key must be a mapped column",
    ):
        invalid_owner_key.__get__(_MorphPost(title="Post"), _MorphPost)

    invalid_owner = morph_many(
        _MorphComment,
        type_column="commentable_type",
        foreign_key="commentable_id",
    )
    with pytest.raises(
        DatabaseConfigurationError,
        match="owner must be a mapped model",
    ):
        invalid_owner.__get__(object(), object)
    comments_descriptor = cast(
        "MorphMany[_MorphComment]",
        vars(_MorphPost)["comments"],
    )
    featured_descriptor = cast(
        "MorphOne[_MorphComment]",
        vars(_MorphPost)["featured_comment"],
    )
    with pytest.raises(AttributeError, match="requires a model instance"):
        comments_descriptor.__get__(None, _MorphPost)
    with pytest.raises(AttributeError, match="requires a model instance"):
        featured_descriptor.__get__(None, _MorphPost)

    async with application:
        post = _MorphPost(id=23, title="Post")
        strict_child = _StrictMorphComment(
            body="required",
            commentable_type="post",
            commentable_id=23,
        )
        with pytest.raises(
            DatabaseConfigurationError, match="must be nullable"
        ):
            post.strict_comments.dissociate(strict_child)

        strict_id_child = _StrictMorphCommentId(
            body="required key",
            commentable_type="post",
            commentable_id=23,
        )
        with pytest.raises(
            DatabaseConfigurationError,
            match="foreign key must be nullable",
        ):
            post.strict_id_comments.dissociate(strict_id_child)


def _create_sync_comment(parent_id: int) -> _MorphComment:
    """Create one related row through the synchronous relation API.

    Args:
        parent_id: Existing owner identifier.

    Returns:
        The created comment with trusted association columns.
    """
    unsaved = _MorphPost(title="Unsaved")
    assert len(unsaved.comments.resolve()) == 0
    assert unsaved.featured_comment.resolve() is None
    post = _MorphPost.query().find(parent_id)
    assert post is not None
    created = post.comments.create({"body": "sync comment"})
    saved = _MorphComment().fill({"body": "saved sync comment"})
    post.comments.save(saved)
    assert post.comments.query().count() == _SYNC_RELATION_COUNT
    assert len(post.comments.resolve()) == _SYNC_RELATION_COUNT
    return created


def _resolve_sync_comment(parent_id: int) -> _MorphComment:
    """Resolve the first related row through sync ORM operations.

    Args:
        parent_id: Existing owner identifier.

    Returns:
        The first comment assigned to the selected post.
    """
    post = _MorphPost.query().find(parent_id)
    assert post is not None
    comment = post.featured_comment.resolve()
    assert comment is not None
    return comment


def _load_sync_morph_eager_relations() -> tuple[
    tuple[int, int, int],
    tuple[int, int, int],
]:
    """Eager-load parent-side morph relations in retrieval and stream paths.

    Returns:
        Comment counts from synchronous retrieval and bounded streaming.
    """
    with assert_query_count(_EXPECTED_MORPH_EAGER_QUERY_COUNT):
        posts = (
            _MorphPost.query()
            .with_("comments", "featured_comment")
            .order_by("id")
            .get()
        )
        assert len(posts) == _EXPECTED_MORPH_PARENT_COUNT
        retrieved_counts = (
            len(posts[0].comments.resolve()),
            len(posts[1].comments.resolve()),
            len(posts[2].comments.resolve()),
        )
        featured = tuple(post.featured_comment.resolve() for post in posts)
    assert featured[0] is not None
    assert featured[1] is not None
    assert featured[2] is None

    with (
        assert_query_count(_EXPECTED_MORPH_STREAM_QUERY_COUNT),
        _MorphPost.query()
        .with_("comments")
        .order_by("id")
        .stream(batch_size=2) as stream,
    ):
        streamed_posts = tuple(stream)
        assert len(streamed_posts) == _EXPECTED_MORPH_PARENT_COUNT
        streamed_counts = (
            len(streamed_posts[0].comments.resolve()),
            len(streamed_posts[1].comments.resolve()),
            len(streamed_posts[2].comments.resolve()),
        )
    return retrieved_counts, streamed_counts


def _load_sync_morph_existence_queries() -> tuple[
    tuple[int, ...],
    tuple[int, ...],
    tuple[int, ...],
    tuple[int, ...],
]:
    """Run sync morph existence and constrained eager queries.

    Returns:
        Matching owner keys and child keys for each relationship operation.
    """
    matched = (
        _MorphPost.query()
        .where_has(
            "comments",
            lambda query: query.where("body", "match"),
        )
        .get()
    )
    missing = _MorphPost.query().where_doesnt_have("comments").get()
    with (
        assert_query_count(2),
        _MorphPost.query()
        .with_where_has(
            "comments",
            lambda query: query.where("body", "match"),
        )
        .stream(batch_size=2) as stream,
    ):
        constrained = tuple(stream)
        assert len(constrained) == 1
        related_keys = constrained[0].comments.resolve().model_keys()
    with assert_query_count(1):
        aggregates = (
            _MorphPost.query()
            .with_count("comments")
            .with_exists("comments", attribute="comments_exist")
            .with_sum("comments", "score", attribute="comments_sum")
            .with_avg("comments", "score", attribute="comments_avg")
            .with_min("comments", "score", attribute="comments_min")
            .with_max("comments", "score", attribute="comments_max")
            .order_by("id")
            .get()
        )
    assert tuple(model.comments_count for model in aggregates) == (2, 1, 0)
    assert tuple(model.comments_exist for model in aggregates) == (
        True,
        True,
        False,
    )
    assert tuple(model.comments_sum for model in aggregates) == (15, 20, None)
    assert tuple(model.comments_avg for model in aggregates) == (
        7.5,
        20.0,
        None,
    )
    assert tuple(model.comments_min for model in aggregates) == (5, 20, None)
    assert tuple(model.comments_max for model in aggregates) == (10, 20, None)
    with assert_query_count(2):
        deferred_aggregates = _MorphPost.query().get()
        deferred_aggregates.load_aggregate(
            "comments",
            "count",
            attribute="comments_count",
        )
    assert tuple(model.comments_count for model in deferred_aggregates) == (
        2,
        1,
        0,
    )
    return (
        _integer_keys(matched.model_keys()),
        _integer_keys(missing.model_keys()),
        tuple(model.id for model in constrained),
        _integer_keys(related_keys),
    )


async def _seed_morph_existence_fixture() -> tuple[
    _MorphPost,
    _MorphPost,
    _MorphPost,
    _MorphAuthor,
    _MorphComment,
]:
    """Create visible, hidden, empty, nested, and cross-type morph rows.

    Returns:
        Matched, unmatched, empty parents, nested author, and matching child.
    """
    await _create_schema()
    matched_post = await _MorphPost.create_async({"title": "Matched"})
    unmatched_post = await _MorphPost.create_async({"title": "Unmatched"})
    empty_post = await _MorphPost.create_async({"title": "Empty"})
    video = await _MorphVideo.create_async({"title": "Video"})
    author = await _MorphAuthor.create_async({"name": "Ada"})
    matching_comment = await matched_post.comments.create_async(
        {"body": "match", "author_id": author.id, "score": 10},
    )
    await matched_post.comments.create_async(
        {"body": "ignore", "score": 5},
    )
    await matched_post.comments.create_async(
        {"body": "hidden", "score": 1000, "is_visible": False},
    )
    await unmatched_post.comments.create_async(
        {"body": "ignore", "score": 20},
    )
    await video.comments.create_async({"body": "match", "score": 99})
    return matched_post, unmatched_post, empty_post, author, matching_comment


def _integer_keys(keys: tuple[object, ...]) -> tuple[int, ...]:
    """Validate fixture identifiers before comparing sync results.

    Args:
        keys: ModelCollection identifiers returned by the public API.

    Returns:
        Integer primary keys stored by these fixtures.
    """
    identifiers: list[int] = []
    for key in keys:
        if not isinstance(key, int):
            raise TypeError
        identifiers.append(key)
    return tuple(identifiers)


async def _create_schema() -> None:
    """Create the tables needed for morph relationship integration tests.

    Polymorphic keys cannot use a conventional single-table foreign key.
    """
    await DB.statement_async(
        "CREATE TABLE database_morph_one_many_authors ("
        "id INTEGER PRIMARY KEY, name TEXT NOT NULL, "
        "created_at TIMESTAMP, updated_at TIMESTAMP)"
    )
    await DB.statement_async(
        "CREATE TABLE database_morph_one_many_posts ("
        "id INTEGER PRIMARY KEY, title TEXT NOT NULL, public_key INTEGER, "
        "created_at TIMESTAMP, updated_at TIMESTAMP)"
    )
    await DB.statement_async(
        "CREATE TABLE database_morph_one_many_default_posts ("
        "id INTEGER PRIMARY KEY, title TEXT NOT NULL, "
        "created_at TIMESTAMP, updated_at TIMESTAMP)"
    )
    await DB.statement_async(
        "CREATE TABLE database_morph_one_many_videos ("
        "id INTEGER PRIMARY KEY, title TEXT NOT NULL, "
        "created_at TIMESTAMP, updated_at TIMESTAMP)"
    )
    await DB.statement_async(
        "CREATE TABLE database_morph_one_many_comments ("
        "id INTEGER PRIMARY KEY, body TEXT NOT NULL, score INTEGER, "
        "author_id INTEGER, is_visible BOOLEAN NOT NULL DEFAULT 1, "
        "commentable_type TEXT, "
        "commentable_id INTEGER, created_at TIMESTAMP, updated_at TIMESTAMP)"
    )
    await DB.statement_async(
        "CREATE TABLE database_morph_one_many_references ("
        "id INTEGER PRIMARY KEY, post_id INTEGER NOT NULL, "
        "created_at TIMESTAMP, updated_at TIMESTAMP, "
        "FOREIGN KEY(post_id) REFERENCES database_morph_one_many_posts(id))"
    )
