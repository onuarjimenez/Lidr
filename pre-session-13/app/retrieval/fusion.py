"""Reciprocal Rank Fusion: merge rankings using only positions, never raw scores."""


def reciprocal_rank_fusion(rankings: list[list[int]], k: int = 60) -> list[int]:
    """Each ranking adds 1 / (k + position) to an id. A higher k flattens the weight of the top positions."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for position, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + position)
    return sorted(scores, key=lambda item: scores[item], reverse=True)
