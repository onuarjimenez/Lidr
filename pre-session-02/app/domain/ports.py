from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LLMCompletion:
    text: str
    model: str
    provider: str


class LLMProvider(Protocol):
    async def complete(self, system: str, user: str) -> LLMCompletion: ...

