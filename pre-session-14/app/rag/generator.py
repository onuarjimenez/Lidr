"""Structured estimate generation with the OpenAI Responses API."""

from dataclasses import dataclass

import structlog
from openai import APIError, AsyncOpenAI
from pydantic import ValidationError

from app.prompts.loader import render_rag_prompt
from app.providers.openai_provider import MODEL_COSTS
from app.rag.schemas import Estimate, RetrievedChunk

log = structlog.get_logger()
MAX_ATTEMPTS = 2  # one retry when the model breaks the line integrity rules


class GenerationError(Exception):
    pass


@dataclass
class Generated:
    estimate: Estimate
    model: str
    tokens_in: int
    tokens_out: int
    cost_usd: float | None


class EstimateGenerator:
    def __init__(self, api_key: str, model: str) -> None:
        self._api_key = api_key
        self._model = model

    async def generate(self, description: str, chunks: list[RetrievedChunk]) -> Generated:
        if not self._api_key:
            raise GenerationError("Set OPENAI_API_KEY in .env.")
        system, user = render_rag_prompt(description, [chunk.model_dump() for chunk in chunks])
        options = {"reasoning": {"effort": "none"}} if self._model.startswith(("gpt-5", "gpt-6")) else {}
        tokens_in = tokens_out = 0
        cached = 0
        async with AsyncOpenAI(api_key=self._api_key, timeout=90.0, max_retries=0) as client:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                try:
                    response = await client.responses.parse(
                        model=self._model,
                        input=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                        text_format=Estimate,
                        **options,
                    )
                except ValidationError as exc:
                    log.warning("estimate_integrity_violation", attempt=attempt, error=str(exc)[:300])
                    continue
                except APIError as exc:
                    raise GenerationError("OpenAI could not generate the estimate.") from exc
                usage = response.usage
                tokens_in += usage.input_tokens
                tokens_out += usage.output_tokens
                cached += usage.input_tokens_details.cached_tokens
                if response.output_parsed is None:
                    raise GenerationError("The model refused or returned no estimate.")
                return Generated(response.output_parsed, self._model, tokens_in, tokens_out, _cost(self._model, tokens_in, cached, tokens_out))
        raise GenerationError("The model kept breaking the line integrity rules.")


def _cost(model: str, tokens_in: int, cached: int, tokens_out: int) -> float | None:
    if model not in MODEL_COSTS:
        return None
    hit, miss, out = MODEL_COSTS[model]
    return (cached * hit + (tokens_in - cached) * miss + tokens_out * out) / 1_000_000
