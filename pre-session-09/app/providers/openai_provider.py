from openai import APIError, AsyncOpenAI

from app.domain.errors import ProviderError, ProviderNotConfiguredError
from app.domain.ports import ChatMessage, LLMCompletion


# USD por millón de tokens: (entrada en caché, entrada sin caché, salida).
# La entrada sin caché usa el precio de escritura en caché, así el costo medido es un máximo.
# https://developers.openai.com/api/docs/pricing
MODEL_COSTS = {"gpt-6-luna": (0.01, 0.125, 0.5)}


def _usage(model: str, usage) -> tuple[int, int, float | None]:
    if usage is None:
        return 0, 0, None
    if model not in MODEL_COSTS:
        return usage.prompt_tokens, usage.completion_tokens, None
    hit_price, miss_price, out_price = MODEL_COSTS[model]
    hit = getattr(usage.prompt_tokens_details, "cached_tokens", 0) or 0
    cost = hit * hit_price + (usage.prompt_tokens - hit) * miss_price + usage.completion_tokens * out_price
    return usage.prompt_tokens, usage.completion_tokens, cost / 1_000_000


def _reasoning(model: str) -> dict:
    """Sin razonamiento en los modelos que lo admiten: menos latencia y costo."""
    return {"reasoning_effort": "none"} if model.startswith(("gpt-5", "gpt-6")) else {}


class OpenAIProvider:
    def __init__(self, api_key: str, model: str) -> None:
        self._api_key = api_key
        self._model = model

    async def complete(self, messages: list[ChatMessage], *, json_mode: bool = False) -> LLMCompletion:
        if not self._api_key:
            raise ProviderNotConfiguredError("Configura OPENAI_API_KEY en .env.")

        options = {"response_format": {"type": "json_object"}} if json_mode else {}
        try:
            async with AsyncOpenAI(
                api_key=self._api_key,
                timeout=60.0,
                max_retries=0,
            ) as client:
                response = await client.chat.completions.create(
                    model=self._model,
                    messages=[{"role": m.role, "content": m.content} for m in messages],
                    **_reasoning(self._model),
                    **options,
                )
        except APIError as exc:
            raise ProviderError("OpenAI no pudo generar la estimación.") from exc

        content = response.choices[0].message.content if response.choices else None
        if not content or not content.strip():
            raise ProviderError("OpenAI devolvió una respuesta vacía.")

        # Se usa el modelo configurado: la respuesta puede traer el nombre de una versión concreta.
        tokens_in, tokens_out, cost = _usage(self._model, response.usage)
        return LLMCompletion(
            text=content.strip(),
            model=response.model,
            provider="openai",
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost,
        )
