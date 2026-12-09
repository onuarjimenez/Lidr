from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException
from openai import AsyncOpenAI
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.loop import AgentError, EstimationAgent, FinalEstimate, TraceStep
from app.agent.tools import ToolContext
from app.config import Settings
from app.db.session import get_session
from app.dependencies import get_settings
from app.embedding_pipeline.embedder import OpenAIEmbedder
from app.embedding_pipeline.router import get_embedder

router = APIRouter(tags=["Agent"])


class AgentRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=50_000)


class AgentResponse(BaseModel):
    request_id: str
    estimate: FinalEstimate
    trace: list[TraceStep]
    iterations: int
    tool_calls: dict[str, int]
    total_matches_calculation: bool | None
    model: str
    tokens_in: int
    tokens_out: int


def get_agent(settings: Annotated[Settings, Depends(get_settings)]) -> EstimationAgent:
    api_key = settings.openai_api_key.get_secret_value().strip()
    if not api_key:
        raise HTTPException(status_code=503, detail="Set OPENAI_API_KEY in .env.")
    client = AsyncOpenAI(api_key=api_key, timeout=180.0, max_retries=1)
    return EstimationAgent(client, settings.agent_model, settings.agent_reasoning_effort, settings.agent_max_iterations)


@router.post("/api/v1/estimate/agent", response_model=AgentResponse)
async def estimate_with_agent(
    request: AgentRequest,
    agent: Annotated[EstimationAgent, Depends(get_agent)],
    embedder: Annotated[OpenAIEmbedder, Depends(get_embedder)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AgentResponse:
    try:
        result = await agent.run(request.transcript, ToolContext(session, embedder))
    except AgentError as exc:
        structlog.get_logger().error("agent_failed", error=str(exc))
        raise HTTPException(status_code=502, detail="The agent could not produce an estimate.") from exc
    return AgentResponse(
        request_id=structlog.contextvars.get_contextvars().get("request_id", ""),
        estimate=result.estimate,
        trace=result.trace,
        iterations=result.iterations,
        tool_calls=result.tool_calls,
        total_matches_calculation=result.total_matches_calculation,
        model=result.model,
        tokens_in=result.tokens_in,
        tokens_out=result.tokens_out,
    )
