from functools import lru_cache
from time import perf_counter
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from openai import OpenAIError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db import models
from app.db.session import get_session
from app.dependencies import get_settings
from app.embedding_pipeline.chunker import JSONStructuralChunker
from app.embedding_pipeline.embedder import OpenAIEmbedder
from app.embedding_pipeline.schemas import (
    IngestRequest,
    IngestResponse,
    SearchRequest,
    SearchResponse,
    SearchResult,
)
from app.retrieval.reranker import CrossEncoderReranker
from app.retrieval.search import hybrid_search, vector_search

CHUNK_TYPE = "budget_component"

router = APIRouter(tags=["Embeddings"])


def get_embedder(settings: Annotated[Settings, Depends(get_settings)]) -> OpenAIEmbedder:
    api_key = settings.openai_api_key.get_secret_value().strip()
    if not api_key:
        raise HTTPException(status_code=503, detail="Configura OPENAI_API_KEY en .env.")
    return OpenAIEmbedder.from_api_key(api_key)


@lru_cache
def _reranker(model_name: str) -> CrossEncoderReranker:
    return CrossEncoderReranker(model_name)


def get_reranker(settings: Annotated[Settings, Depends(get_settings)]) -> CrossEncoderReranker:
    return _reranker(settings.reranker_model)  # the model itself loads on first use


def _embedding_error(exc: OpenAIError) -> HTTPException:
    structlog.get_logger().error("embedding_failed", error=str(exc))
    return HTTPException(status_code=500, detail="No se pudieron generar los embeddings.")


@router.post("/embeddings/ingest", response_model=IngestResponse, responses={409: {"description": "Ya ingestado"}})
async def ingest(
    request: IngestRequest,
    embedder: Annotated[OpenAIEmbedder, Depends(get_embedder)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    started = perf_counter()
    # Una sola transacción: si algo falla no queda un documento sin chunks.
    async with session.begin():
        # El bloqueo evita que dos peticiones simultáneas dupliquen el mismo source_path.
        await session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(request.source_path, 0))))
        existing = await session.scalar(
            select(models.Document.id).where(models.Document.source_path == request.source_path)
        )
        if existing is not None:
            return JSONResponse(status_code=409, content={"detail": "Document already ingested", "document_id": existing})

        document = models.Document(
            source_path=request.source_path,
            document_type=request.document_type,
            meta=request.content.model_dump(include={"budget_id", "client_metadata", "year", "main_technology"}),
        )
        session.add(document)
        await session.flush()

        chunks = JSONStructuralChunker().chunk([request.content])
        try:
            embedded = await run_in_threadpool(embedder.embed_many, chunks)
        except OpenAIError as exc:
            raise _embedding_error(exc) from exc
        session.add_all(
            models.Chunk(
                document_id=document.id,
                chunk_type=CHUNK_TYPE,
                content=chunk.text,
                embedding=chunk.embedding,
                meta=chunk.metadata,
            )
            for chunk in embedded
        )

    return IngestResponse(
        document_id=document.id,
        chunks_created=len(embedded),
        embedding_dimension=models.EMBEDDING_DIMENSION,
        ingestion_time_ms=round((perf_counter() - started) * 1000),
    )


@router.post("/search", response_model=SearchResponse)
async def search(
    request: SearchRequest,
    embedder: Annotated[OpenAIEmbedder, Depends(get_embedder)],
    session: Annotated[AsyncSession, Depends(get_session)],
    reranker: Annotated[CrossEncoderReranker, Depends(get_reranker)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> SearchResponse:
    started = perf_counter()
    try:
        vector = await run_in_threadpool(embedder.embed_one, request.query)
    except OpenAIError as exc:
        raise _embedding_error(exc) from exc

    rerank = settings.rerank_enabled if request.rerank is None else request.rerank
    # Recall-then-rerank: fetch a wide candidate set only when something will reorder it.
    limit = max(settings.recall_k, request.k) if rerank else request.k
    if request.mode == "hybrid":
        # Each branch needs depth for the fusion to be meaningful, even without reranking.
        rows = await hybrid_search(session, request.query, vector, max(settings.recall_k, request.k), settings.rrf_k)
        rows = rows[:limit]
    else:
        rows = await vector_search(session, vector, limit)
    if rerank:
        rows = await run_in_threadpool(
            lambda: reranker.rerank(request.query, rows, top_n=request.k, text_of=lambda row: row[0].content)
        )
    return SearchResponse(
        query=request.query,
        k=request.k,
        search_time_ms=round((perf_counter() - started) * 1000),
        results=[
            SearchResult(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                chunk_type=chunk.chunk_type,
                content=chunk.content,
                distance=value,
                metadata=chunk.meta,
            )
            for chunk, value in rows
        ],
    )
