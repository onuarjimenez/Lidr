import logging
from time import perf_counter

import structlog
from pydantic import ValidationError

from app.domain.errors import ProviderError
from app.domain.ports import ChatMessage, LLMCompletion, LLMProvider
from app.domain.sessions import ProjectMetadata, Session
from app.prompts.loader import SESSION_PROMPT_VERSION, render_estimation_prompt, render_metadata_prompt
from app.schemas import SessionEstimationResponse, SessionTurn

logger = logging.getLogger(__name__)


def _total_cost(calls: list[LLMCompletion]) -> float | None:
    costs = [call.cost_usd for call in calls]
    return None if None in costs else round(sum(costs), 8)


class EstimateInSession:
    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm

    async def execute(
        self, session_id: str, session: Session, turn: SessionTurn, attachment_chars: int
    ) -> SessionEstimationResponse:
        async with session.lock:
            started = perf_counter()
            system, user = render_estimation_prompt(
                turn,
                version=SESSION_PROMPT_VERSION,
                project_metadata=session.metadata.model_dump(exclude_defaults=True),
            )
            completion = await self._llm.complete(session.history.to_messages_list(system, user))
            session.history.add_turn(user, completion.text)
            extraction = await self._update_metadata(session, user, completion.text)
            calls = [completion] + ([extraction] if extraction else [])
            session.turn_count += 1
            session.last_turn = {
                "turn_index": session.turn_count,
                "session_id": session_id,
                "enriched_transcript_chars": len(turn.description),
                "attachments_total_chars": attachment_chars,
                "messages_in_window": 2 * len(session.history),
                "anchors_count": 0,
                "summary_chars": 0,
                "tokens_in": sum(c.tokens_in for c in calls),
                "tokens_out": sum(c.tokens_out for c in calls),
                "cost_usd": _total_cost(calls),
                "latency_ms": round((perf_counter() - started) * 1000),
                "cache_hit_kind": "none",
                "last_resolved_tier": "none",
            }
            structlog.get_logger().info("turn_observed", **session.last_turn)
            return SessionEstimationResponse(
                text=completion.text,
                prompt_version=SESSION_PROMPT_VERSION,
                project_metadata=session.metadata,
                metadata_updated=extraction is not None,
            )

    async def _update_metadata(self, session: Session, user: str, answer: str) -> LLMCompletion | None:
        """Si el extractor falla se conserva la memoria anterior y la estimación se entrega igual."""
        system, content = render_metadata_prompt(session.metadata.model_dump(), user, answer)
        try:
            completion = await self._llm.complete(
                [ChatMessage("system", system), ChatMessage("user", content)], json_mode=True
            )
            session.metadata = session.metadata.merge(ProjectMetadata.model_validate_json(completion.text))
        except (ProviderError, ValidationError):
            logger.warning("No se pudo actualizar project_metadata", exc_info=True)
            return None
        return completion
