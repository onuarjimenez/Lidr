from typing import Annotated, Literal
from uuid import uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException
from langgraph.types import Command
from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools import ToolContext
from app.config import Settings
from app.db.session import get_session
from app.dependencies import get_settings
from app.embedding_pipeline.embedder import OpenAIEmbedder
from app.embedding_pipeline.router import get_embedder
from app.graph.checkpoint import get_checkpointer
from app.graph.llm import GraphDeps
from app.multiagent.build import build_multiagent_graph
from app.multiagent.tools import ToolBox

router = APIRouter(tags=["Multi-agent"])
log = structlog.get_logger()
AWAITING = "awaiting_human_review"


class EstimateRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=50_000)
    estimation_id: str | None = Field(default=None, max_length=100)  # becomes the thread_id


class ResumeRequest(BaseModel):
    decision: Literal["approve", "adjust", "reject"]
    component_hours: dict[str, float] | None = None  # only used by "adjust"
    comment: str | None = Field(default=None, max_length=1000)


class EstimateResponse(BaseModel):
    request_id: str
    estimation_id: str
    status: str
    estimate: dict | None
    confidence: float | None
    route: list[dict]
    errors: list[str]
    review: dict | None = None  # present while awaiting a human


async def get_graph(
    settings: Annotated[Settings, Depends(get_settings)],
    embedder: Annotated[OpenAIEmbedder, Depends(get_embedder)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    client = AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value().strip(), timeout=90.0, max_retries=1)
    checkpointer = await get_checkpointer(settings.database_url)
    deps = GraphDeps(session, embedder, client, settings.llm_model)
    return build_multiagent_graph(checkpointer, deps, ToolBox(ToolContext(session, embedder)), settings.confidence_threshold)


def _response(estimation_id: str, result: dict) -> EstimateResponse:
    interrupts = result.get("__interrupt__")
    return EstimateResponse(
        request_id=structlog.contextvars.get_contextvars().get("request_id", ""),
        estimation_id=estimation_id,
        status=AWAITING if interrupts else result["status"],
        estimate=None if interrupts else result["estimate"],
        confidence=result.get("confidence"),
        route=result["route"],
        errors=result["errors"],
        review=interrupts[0].value if interrupts else None,
    )


@router.post("/api/v1/estimate/multiagent", response_model=EstimateResponse)
async def estimate_multiagent(request: EstimateRequest, graph: Annotated[object, Depends(get_graph)]) -> EstimateResponse:
    estimation_id = request.estimation_id or uuid4().hex
    initial = {"transcript": request.transcript, "budget_matches": [], "errors": [], "contributions": [], "route": []}
    try:
        result = await graph.ainvoke(initial, {"configurable": {"thread_id": estimation_id}})
    except OpenAIError as exc:
        log.error("multiagent_failed", estimation_id=estimation_id, error=str(exc))
        raise HTTPException(status_code=502, detail="The estimate could not be generated.") from exc
    return _response(estimation_id, result)


@router.post("/api/v1/estimate/multiagent/{estimation_id}/resume", response_model=EstimateResponse)
async def resume_multiagent(
    estimation_id: str, decision: ResumeRequest, graph: Annotated[object, Depends(get_graph)]
) -> EstimateResponse:
    config = {"configurable": {"thread_id": estimation_id}}
    snapshot = await graph.aget_state(config)
    if not snapshot.values:
        raise HTTPException(status_code=404, detail="Unknown estimation_id.")
    if not any(task.interrupts for task in snapshot.tasks):
        raise HTTPException(status_code=409, detail="This estimation is not waiting for a human decision.")
    log.info("human_decision", estimation_id=estimation_id, decision=decision.decision, comment=decision.comment)
    result = await graph.ainvoke(Command(resume=decision.model_dump()), config)
    return _response(estimation_id, result)
