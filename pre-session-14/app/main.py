from contextlib import asynccontextmanager
from uuid import uuid4

import logfire
import structlog
from fastapi import FastAPI, Request

from app.embedding_pipeline.router import router as embeddings_router
from app.agent.router import router as agent_router
from app.graph.checkpoint import close_checkpointer
from app.graph.router import router as graph_router
from app.multiagent.router import router as multiagent_router
from app.rag.router import router as rag_router
from app.routers.estimations import router
from app.routers.sessions import router as sessions_router

# Without a LOGFIRE_TOKEN nothing leaves this machine: spans are only printed to the console.
logfire.configure(send_to_logfire="if-token-present", service_name="estimator-ai")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    await close_checkpointer()


app = FastAPI(
    lifespan=lifespan,
    title="Estimador de software",
    description="Genera estimaciones con parámetros tipados y prompts versionados.",
)
app.include_router(router)
app.include_router(sessions_router)
app.include_router(embeddings_router)
app.include_router(rag_router)
app.include_router(agent_router)
app.include_router(graph_router)
app.include_router(multiagent_router)
logfire.instrument_fastapi(app)
logfire.instrument_asyncpg()
logfire.instrument_httpx()


@app.middleware("http")
async def bind_request_id(request: Request, call_next):
    """Every log line of a request carries its request_id."""
    request_id = request.headers.get("x-request-id") or uuid4().hex
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)
    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    return response


@app.get("/health", tags=["Servicio"])
async def health() -> dict[str, str]:
    return {"status": "ok"}

