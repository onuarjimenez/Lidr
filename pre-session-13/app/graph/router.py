from typing import Annotated
from uuid import uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException
from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.session import get_session
from app.dependencies import get_settings
from app.embedding_pipeline.embedder import OpenAIEmbedder
from app.embedding_pipeline.router import get_embedder
from app.graph.build import build_graph
from app.graph.checkpoint import get_checkpointer
from app.graph.llm import GraphDeps

router = APIRouter(tags=["Graph"])
log = structlog.get_logger()


class GraphRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=50_000)
    estimation_id: str | None = Field(default=None, max_length=100)  # becomes the thread_id


class GraphResponse(BaseModel):
    request_id: str
    thread_id: str
    status: str
    estimate: dict | None
    requirements: list[str]
    components: list[dict]
    errors: list[str]


async def get_graph(
    settings: Annotated[Settings, Depends(get_settings)],
    embedder: Annotated[OpenAIEmbedder, Depends(get_embedder)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    client = AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value().strip(), timeout=90.0, max_retries=1)
    checkpointer = await get_checkpointer(settings.database_url)
    return build_graph(checkpointer, GraphDeps(session, embedder, client, settings.llm_model))


@router.post("/api/v1/estimate/graph", response_model=GraphResponse)
async def estimate_with_graph(request: GraphRequest, graph: Annotated[object, Depends(get_graph)]) -> GraphResponse:
    thread_id = request.estimation_id or uuid4().hex
    initial = {"transcript": request.transcript, "budget_matches": [], "errors": []}
    try:
        result = await graph.ainvoke(initial, {"configurable": {"thread_id": thread_id}})
    except OpenAIError as exc:
        log.error("graph_failed", thread_id=thread_id, error=str(exc))
        raise HTTPException(status_code=502, detail="The estimate could not be generated.") from exc
    return GraphResponse(
        request_id=structlog.contextvars.get_contextvars().get("request_id", ""),
        thread_id=thread_id,
        status=result["status"],
        estimate=result["estimate"],
        requirements=result["requirements"],
        components=result["components"],
        errors=result["errors"],
    )
