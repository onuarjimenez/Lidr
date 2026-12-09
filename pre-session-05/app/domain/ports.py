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


class LLMProvider(Protocol):
    async def complete(self, messages: list[ChatMessage], *, json_mode: bool = False) -> LLMCompletion: ...
