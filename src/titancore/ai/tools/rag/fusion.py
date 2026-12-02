"""Fuse independent retrieval ranks without assuming comparable scores.

Applications supply source identity and retain authorization ownership.
"""

from collections.abc import Callable, Hashable, Iterable, Sequence


def reciprocal_rank_fusion[ItemT, KeyT: Hashable](
    groups: Iterable[Sequence[ItemT]],
    *,
    key: Callable[[ItemT], KeyT],
    limit: int = 5,
    rank_constant: int = 60,
) -> list[tuple[ItemT, float]]:
    """Rank unique results from independent retrieval lists.

    Args:
        groups: Ranked result sequences.
        key: Stable complete application identity for each result.
        limit: Nonnegative maximum number of retained results.
        rank_constant: Positive rank smoothing constant.

    Returns:
        Original result objects paired with fused scores.
    """
    if limit < 0 or rank_constant < 1:
        message = (
            "Rank fusion requires a nonnegative limit and positive constant."
        )
        raise ValueError(message)
    scores: dict[KeyT, float] = {}
    values: dict[KeyT, ItemT] = {}
    for group in groups:
        seen: set[KeyT] = set()
        for rank, item in enumerate(group, 1):
            identity = key(item)
            if identity in seen:
                continue
            seen.add(identity)
            scores[identity] = scores.get(identity, 0.0) + 1 / (
                rank_constant + rank
            )
            values[identity] = item
    selected = sorted(
        scores, key=lambda identity: scores[identity], reverse=True
    )
    return [
        (values[identity], scores[identity]) for identity in selected[:limit]
    ]


__all__ = ["reciprocal_rank_fusion"]
