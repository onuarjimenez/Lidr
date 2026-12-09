from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.application.estimate_project import EstimateProject
from app.dependencies import get_estimate_project
from app.domain.errors import ProviderError, ProviderNotConfiguredError
from app.schemas import EstimationRequest, EstimationResponse

router = APIRouter(tags=["Estimaciones"])


@router.post(
    "/estimate",
    response_model=EstimationResponse,
    summary="Estima un proyecto a partir de la transcripción de una reunión",
    responses={
        502: {"description": "Error de OpenAI"},
        503: {"description": "Falta configurar la clave de OpenAI"},
    },
)
async def estimate(
    payload: EstimationRequest,
    use_case: Annotated[EstimateProject, Depends(get_estimate_project)],
) -> EstimationResponse:
    try:
        completion = await use_case.execute(payload.transcription)
    except ProviderNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return EstimationResponse(
        estimation=completion.text,
        model=completion.model,
        provider=completion.provider,
    )

