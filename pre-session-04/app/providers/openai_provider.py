from collections.abc import AsyncIterator

from openai import APIError, AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam

from app.domain.errors import ProviderError, ProviderNotConfiguredError
from app.domain.ports import LLMCompletion, LLMStreamUsage


def _messages(system: str, user: str) -> list[ChatCompletionMessageParam]:
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _reasoning(model: str) -> dict:
    """Sin razonamiento en los modelos que lo admiten: menos latencia y costo."""
    return {"reasoning_effort": "none"} if model.startswith(("gpt-5", "gpt-6")) else {}


class OpenAIProvider:
    def __init__(self, api_key: str, model: str) -> None:
        self._api_key = api_key
        self._model = model
        self._options = _reasoning(model)

    def _client(self) -> AsyncOpenAI:
        if not self._api_key:
            raise ProviderNotConfiguredError("Configura OPENAI_API_KEY en .env.")

        return AsyncOpenAI(
            api_key=self._api_key,
            timeout=60.0,
            max_retries=0,
        )

    async def complete(self, system: str, user: str) -> LLMCompletion:
        try:
            async with self._client() as client:
                response = await client.chat.completions.create(
                    model=self._model,
                    messages=_messages(system, user),
                    **self._options,
                )
        except APIError as exc:
            raise ProviderError("OpenAI no pudo generar la estimación.") from exc

        content = response.choices[0].message.content if response.choices else None
        if not content or not content.strip():
            raise ProviderError("OpenAI devolvió una estimación vacía.")

        return LLMCompletion(text=content.strip(), model=response.model, provider="openai")

    async def stream(self, system: str, user: str) -> AsyncIterator[str | LLMStreamUsage]:
        model = self._model
        usage = None
        finish_reason = None
        has_text = False

        try:
            async with self._client() as client:
                response = await client.chat.completions.create(
                    model=self._model,
                    messages=_messages(system, user),
                    **self._options,
                    stream=True,
                    stream_options={"include_usage": True},
                )
                async with response:
                    async for chunk in response:
                        model = chunk.model or model
                        if chunk.usage is not None:
                            usage = chunk.usage
                        if chunk.choices:
                            choice = chunk.choices[0]
                            finish_reason = choice.finish_reason or finish_reason
                            if choice.delta.content:
                                has_text = has_text or bool(choice.delta.content.strip())
                                yield choice.delta.content
        except APIError as exc:
            raise ProviderError("OpenAI no pudo completar la estimación.") from exc

        if finish_reason != "stop":
            raise ProviderError("OpenAI interrumpió la generación de la estimación.")
        if not has_text:
            raise ProviderError("OpenAI devolvió una estimación vacía.")

        yield LLMStreamUsage(
            model=model,
            input_tokens=usage.prompt_tokens if usage is not None else None,
            output_tokens=usage.completion_tokens if usage is not None else None,
        )

