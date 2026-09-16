"""Composition root de la aplicacion."""

from fastapi import FastAPI

from app.config import get_settings
from app.context.examples import ESTIMATION_EXAMPLES
from app.routers import estimations

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Genera estimaciones de software a partir de transcripciones de reunion.\n\n"
        "**Arquitectura CAG (Cache-Augmented Generation)**: el corpus completo de "
        "estimaciones historicas se inyecta en el system prompt en cada llamada. "
        "Sin base de datos, sin retrieval, sin persistencia. El servicio es stateless."
    ),
    docs_url="/docs",
)

app.include_router(estimations.router, prefix="/api/v1")


@app.get("/health", tags=["system"], summary="Estado del servicio")
async def health() -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "provider": settings.llm_provider,
        "model": settings.llm_model,
        "architecture": "CAG",
        "context_examples": len(ESTIMATION_EXAMPLES),
        "api_key_configured": bool(
            settings.anthropic_api_key
            if settings.llm_provider == "anthropic"
            else settings.openai_api_key
        ),
    }
