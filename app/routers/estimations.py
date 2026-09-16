"""Adaptador HTTP. No contiene logica de negocio: valida, delega y serializa."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.services.llm_service import generate_estimation

router = APIRouter(tags=["estimations"])


class EstimationRequest(BaseModel):
    transcription: str = Field(
        ...,
        min_length=50,
        max_length=50_000,
        description="Texto completo de la transcripcion de la reunion con el cliente.",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "transcription": (
                        "En la reunion con el equipo de marketing, el cliente explico "
                        "que necesita una landing page con formulario de contacto, "
                        "integracion con su CRM actual (HubSpot), y una seccion de blog "
                        "con editor WYSIWYG. El plazo ideal seria tenerlo listo en 4 "
                        "semanas. El diseno ya existe en Figma."
                    )
                }
            ]
        }
    }


class EstimationResponse(BaseModel):
    estimation: str
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float
    context_examples: int = Field(
        ..., description="Numero de estimaciones previas inyectadas en el prompt (CAG)."
    )
    generated_at: datetime


@router.post(
    "/estimate",
    response_model=EstimationResponse,
    status_code=status.HTTP_200_OK,
    summary="Genera una estimacion de software a partir de una transcripcion",
)
async def estimate(
    payload: EstimationRequest,
    settings: Annotated[Settings, Depends(get_settings)],
) -> EstimationResponse:
    try:
        result = await generate_estimation(payload.transcription, settings)
    except RuntimeError as exc:
        # Configuracion incompleta (falta API key)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, f"Error al llamar al proveedor LLM: {exc}"
        ) from exc

    return EstimationResponse(
        estimation=result.estimation,
        model=result.model,
        provider=result.provider,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        estimated_cost_usd=result.estimated_cost_usd,
        context_examples=result.context_examples,
        generated_at=datetime.now(timezone.utc),
    )
