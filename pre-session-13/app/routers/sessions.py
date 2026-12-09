from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.application.estimate_in_session import EstimateInSession
from app.config import Settings
from app.dependencies import get_estimate_in_session, get_session_store, get_settings
from app.domain.errors import ProviderError, ProviderNotConfiguredError
from app.domain.sessions import SessionStore
from app.infrastructure.attachments import MAX_FILE_BYTES, MAX_FILES, AttachmentError, with_attachments
from app.schemas import (
    DetailLevel,
    OutputFormat,
    ProjectType,
    SessionCreated,
    SessionEstimationResponse,
    SessionSnapshot,
    SessionTurn,
)

router = APIRouter(prefix="/sessions", tags=["Sesiones"])


@router.post("", status_code=201, response_model=SessionCreated)
async def create_session(
    store: Annotated[SessionStore, Depends(get_session_store)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> SessionCreated:
    return SessionCreated(session_id=store.create(settings.max_turns))


@router.get("/{session_id}", response_model=SessionSnapshot)
async def get_session(
    session_id: str, store: Annotated[SessionStore, Depends(get_session_store)]
) -> SessionSnapshot:
    session = store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="La sesión no existe. Crea una nueva.")
    return SessionSnapshot(
        message_count=2 * len(session.history),
        project_metadata=session.metadata,
        last_turn=session.last_turn,
    )


@router.post("/{session_id}/estimate", response_model=SessionEstimationResponse)
async def estimate_in_session(
    session_id: str,
    store: Annotated[SessionStore, Depends(get_session_store)],
    use_case: Annotated[EstimateInSession, Depends(get_estimate_in_session)],
    transcript: Annotated[str, Form(min_length=1, max_length=20_000)],
    project_type: Annotated[ProjectType, Form()] = ProjectType.WEB_SAAS,
    detail_level: Annotated[DetailLevel, Form()] = DetailLevel.MEDIUM,
    output_format: Annotated[OutputFormat, Form()] = OutputFormat.PHASES_TABLE,
    attachments: Annotated[list[UploadFile] | None, File()] = None,
) -> SessionEstimationResponse:
    session = store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="La sesión no existe. Crea una nueva.")
    if not transcript.strip():
        raise HTTPException(status_code=422, detail="La transcripción está vacía.")

    uploads = attachments or []
    if len(uploads) > MAX_FILES:
        raise HTTPException(status_code=413, detail=f"Se admiten {MAX_FILES} adjuntos como máximo.")
    # Se lee un byte de más para detectar el exceso sin cargar archivos enormes.
    files = [(" ".join((u.filename or "").split()), await u.read(MAX_FILE_BYTES + 1)) for u in uploads]

    try:
        description, attachment_chars = await run_in_threadpool(with_attachments, transcript.strip(), files)
        turn = SessionTurn(
            description=description,
            project_type=project_type,
            detail_level=detail_level,
            output_format=output_format,
        )
        return await use_case.execute(session_id, session, turn, attachment_chars)
    except AttachmentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except ProviderNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
