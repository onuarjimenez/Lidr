from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException
from openai import OpenAIError

from app.config import Settings
from app.dependencies import get_settings
from app.embedding_pipeline.chunker import JSONStructuralChunker
from app.embedding_pipeline.embedder import USD_PER_MILLION_TOKENS, OpenAIEmbedder
from app.embedding_pipeline.schemas import IngestRequest, IngestResponse

router = APIRouter(prefix="/embeddings", tags=["Embeddings"])


def get_embedder(settings: Annotated[Settings, Depends(get_settings)]) -> OpenAIEmbedder:
    api_key = settings.openai_api_key.get_secret_value().strip()
    if not api_key:
        raise HTTPException(status_code=503, detail="Configura OPENAI_API_KEY en .env.")
    return OpenAIEmbedder.from_api_key(api_key)


# Función síncrona: FastAPI la ejecuta en un hilo y no bloquea el bucle de eventos.
@router.post("/ingest", response_model=IngestResponse)
def ingest(request: IngestRequest, embedder: Annotated[OpenAIEmbedder, Depends(get_embedder)]) -> IngestResponse:
    chunks = JSONStructuralChunker().chunk(request.budgets)
    try:
        embedded = embedder.embed_many(chunks)
    except OpenAIError as exc:
        structlog.get_logger().error("embedding_failed", error=str(exc))
        raise HTTPException(status_code=500, detail="No se pudieron generar los embeddings.") from exc

    total_tokens = sum(chunk.token_count for chunk in chunks)
    return IngestResponse(
        chunks=embedded,
        stats={
            "total_budgets": len(request.budgets),
            "total_chunks": len(embedded),
            "total_tokens": total_tokens,
            "estimated_cost_usd": total_tokens * USD_PER_MILLION_TOKENS / 1_000_000,
        },
    )
