import logging

from pydantic import ValidationError

from app.domain.errors import ProviderError
from app.domain.ports import ChatMessage, LLMProvider
from app.domain.sessions import ProjectMetadata, Session
from app.prompts.loader import SESSION_PROMPT_VERSION, render_estimation_prompt, render_metadata_prompt
from app.schemas import SessionEstimationResponse, SessionTurn

logger = logging.getLogger(__name__)


class EstimateInSession:
    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm

    async def execute(self, session: Session, turn: SessionTurn) -> SessionEstimationResponse:
        async with session.lock:
            system, user = render_estimation_prompt(
                turn,
                version=SESSION_PROMPT_VERSION,
                project_metadata=session.metadata.model_dump(exclude_defaults=True),
            )
            completion = await self._llm.complete(session.history.to_messages_list(system, user))
            session.history.add_turn(user, completion.text)
            updated = await self._update_metadata(session, user, completion.text)
            return SessionEstimationResponse(
                text=completion.text,
                prompt_version=SESSION_PROMPT_VERSION,
                project_metadata=session.metadata,
                metadata_updated=updated,
            )

    async def _update_metadata(self, session: Session, user: str, answer: str) -> bool:
        """Si el extractor falla se conserva la memoria anterior y la estimación se entrega igual."""
        system, content = render_metadata_prompt(session.metadata.model_dump(), user, answer)
        try:
            completion = await self._llm.complete(
                [ChatMessage("system", system), ChatMessage("user", content)], json_mode=True
            )
            session.metadata = session.metadata.merge(ProjectMetadata.model_validate_json(completion.text))
        except (ProviderError, ValidationError):
            logger.warning("No se pudo actualizar project_metadata", exc_info=True)
            return False
        return True
