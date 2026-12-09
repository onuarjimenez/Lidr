"""Candidate retrieval: vector branch, lexical branch and their fusion."""

import re
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models
from app.retrieval.fusion import reciprocal_rank_fusion

Candidate = tuple[models.Chunk, float]  # chunk and its cosine distance to the query


async def vector_search(
    session: AsyncSession, vector: list[float], limit: int, conditions: Sequence = ()
) -> list[Candidate]:
    distance = models.Chunk.embedding.cosine_distance(vector)
    statement = (
        select(models.Chunk, distance.label("distance"))
        .where(models.Chunk.embedding.is_not(None), *conditions)
        .order_by(distance)
        .limit(limit)
    )
    return [(row[0], row[1]) for row in (await session.execute(statement)).all()]


async def lexical_search(session: AsyncSession, query: str, vector: list[float], limit: int) -> list[Candidate]:
    # Terms are joined with OR: requiring every word of a project description would match nothing.
    terms = " OR ".join(re.findall(r"\w+", query))
    ts_query = func.websearch_to_tsquery(models.TEXT_SEARCH_CONFIG, terms)
    statement = (
        select(models.Chunk, models.Chunk.embedding.cosine_distance(vector).label("distance"))
        .where(models.Chunk.embedding.is_not(None), models.Chunk.content_tsv.op("@@")(ts_query))
        .order_by(func.ts_rank_cd(models.Chunk.content_tsv, ts_query).desc(), models.Chunk.id)
        .limit(limit)
    )
    return [(row[0], row[1]) for row in (await session.execute(statement)).all()]


async def hybrid_search(
    session: AsyncSession, query: str, vector: list[float], limit: int, rrf_k: int = 60
) -> list[Candidate]:
    branches = [
        await vector_search(session, vector, limit),
        await lexical_search(session, query, vector, limit),
    ]
    by_id = {chunk.id: (chunk, distance) for branch in branches for chunk, distance in branch}
    fused = reciprocal_rank_fusion([[chunk.id for chunk, _ in branch] for branch in branches], rrf_k)
    return [by_id[chunk_id] for chunk_id in fused[:limit]]
