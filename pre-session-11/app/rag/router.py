from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from openai import OpenAIError
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.session import get_session
from app.dependencies import get_settings
from app.embedding_pipeline.embedder import OpenAIEmbedder
from app.embedding_pipeline.router import _embedding_error, get_embedder
from app.rag.citations import CitationReport, verify_citations
from app.rag.generator import EstimateGenerator, GenerationError
from app.rag.schemas import Estimate, RagEstimateRequest, RetrievedChunk
from app.retrieval.search import vector_search

router = APIRouter(tags=["RAG"])
log = structlog.get_logger()


def get_generator(settings: Annotated[Settings, Depends(get_settings)]) -> EstimateGenerator:
    return EstimateGenerator(settings.openai_api_key.get_secret_value().strip(), settings.llm_model)


class RagEstimateResponse(BaseModel):
    request_id: str
    estimate: Estimate
    total_hours: float
    citation_report: CitationReport
    retrieved_chunks: list[RetrievedChunk]
    model: str
    tokens_in: int
    tokens_out: int
    cost_usd: float | None


@router.post("/api/v1/estimate/rag", response_model=RagEstimateResponse)
async def estimate_with_rag(
    request: RagEstimateRequest,
    embedder: Annotated[OpenAIEmbedder, Depends(get_embedder)],
    session: Annotated[AsyncSession, Depends(get_session)],
    generator: Annotated[EstimateGenerator, Depends(get_generator)],
) -> RagEstimateResponse:
    try:
        vector = await run_in_threadpool(embedder.embed_one, request.description)
    except OpenAIError as exc:
        raise _embedding_error(exc) from exc
    rows = await vector_search(session, vector, request.k)
    if not rows:
        raise HTTPException(status_code=409, detail="No budgets are indexed yet.")
    chunks = [
        RetrievedChunk(
            chunk_id=str(chunk.id),
            document_id=str(chunk.document_id),
            budget_id=chunk.meta.get("budget_id", ""),
            content=chunk.content,
        )
        for chunk, _ in rows
    ]
    try:
        generated = await generator.generate(request.description, chunks)
    except GenerationError as exc:
        log.error("generation_failed", error=str(exc))
        raise HTTPException(status_code=502, detail="The estimate could not be generated.") from exc

    report = verify_citations(
        generated.estimate,
        {chunk.chunk_id for chunk in chunks},
        {chunk.chunk_id: chunk.document_id for chunk in chunks},
    )
    return RagEstimateResponse(
        request_id=structlog.contextvars.get_contextvars().get("request_id", ""),
        estimate=generated.estimate,
        total_hours=generated.estimate.total_hours,
        citation_report=report,
        retrieved_chunks=chunks,
        model=generated.model,
        tokens_in=generated.tokens_in,
        tokens_out=generated.tokens_out,
        cost_usd=generated.cost_usd,
    )
