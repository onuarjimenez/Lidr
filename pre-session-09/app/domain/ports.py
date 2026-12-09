from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class LLMCompletion:
    text: str
    model: str
    provider: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float | None = None  # None: no se pudo calcular


class LLMProvider(Protocol):
    async def complete(self, messages: list[ChatMessage], *, json_mode: bool = False) -> LLMCompletion: ...
