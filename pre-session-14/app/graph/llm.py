from dataclasses import dataclass
from typing import TypeVar

from openai import AsyncOpenAI
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.embedding_pipeline.embedder import OpenAIEmbedder

T = TypeVar("T", bound=BaseModel)


@dataclass
class GraphDeps:
    """Everything the nodes need from the outside world, injected once per run."""

    session: AsyncSession
    embedder: OpenAIEmbedder
    client: AsyncOpenAI
    model: str


async def parse_structured(deps: GraphDeps, system: str, user: str, schema: type[T]) -> T:
    options = {"reasoning": {"effort": "none"}} if deps.model.startswith(("gpt-5", "gpt-6")) else {}
    response = await deps.client.responses.parse(
        model=deps.model,
        input=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        text_format=schema,
        **options,
    )
    if response.output_parsed is None:
        raise ValueError("The model returned no structured output.")
    return response.output_parsed
