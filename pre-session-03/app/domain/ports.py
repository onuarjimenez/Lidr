from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LLMCompletion:
    text: str
    model: str
    provider: str


@dataclass(frozen=True)
class LLMStreamUsage:
    model: str
    input_tokens: int | None
    output_tokens: int | None


class LLMProvider(Protocol):
    async def complete(self, system: str, user: str) -> LLMCompletion: ...

    def stream(self, system: str, user: str) -> AsyncIterator[str | LLMStreamUsage]: ...

