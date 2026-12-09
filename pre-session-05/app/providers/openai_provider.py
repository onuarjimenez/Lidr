from openai import APIError, AsyncOpenAI

from app.domain.errors import ProviderError, ProviderNotConfiguredError
from app.domain.ports import ChatMessage, LLMCompletion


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

        return LLMCompletion(text=content.strip(), model=response.model, provider="openai")
