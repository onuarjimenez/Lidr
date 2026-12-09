from time import perf_counter, sleep

import structlog
from openai import OpenAI, RateLimitError

from app.embedding_pipeline.chunker import EMBEDDING_MODEL
from app.embedding_pipeline.schemas import Chunk, EmbeddedChunk

USD_PER_MILLION_TOKENS = 0.02  # precio de text-embedding-3-small; puede cambiar
BATCH_SIZE = 100
RETRY_WAITS_SECONDS = (1, 2, 4)


class OpenAIEmbedder:
    def __init__(self, client: OpenAI) -> None:
        self._client = client

    @classmethod
    def from_api_key(cls, api_key: str) -> "OpenAIEmbedder":
        # max_retries=0: los reintentos los controla esta clase.
        return cls(OpenAI(api_key=api_key, max_retries=0, timeout=60.0))

    def embed_one(self, text: str) -> list[float]:
        return self._embed([text])[0]

    def embed_many(self, chunks: list[Chunk]) -> list[EmbeddedChunk]:
        embedded = []
        for start in range(0, len(chunks), BATCH_SIZE):
            batch = chunks[start : start + BATCH_SIZE]
            started = perf_counter()
            vectors = self._embed([chunk.text for chunk in batch])
            structlog.get_logger().info(
                "embedding_batch_completed",
                chunks=len(batch),
                tokens=sum(chunk.token_count for chunk in batch),
                latency_ms=round((perf_counter() - started) * 1000),
            )
            embedded.extend(
                EmbeddedChunk(**chunk.model_dump(), embedding=vector)
                for chunk, vector in zip(batch, vectors, strict=True)
            )
        return embedded

    def _embed(self, texts: list[str]) -> list[list[float]]:
        for wait in RETRY_WAITS_SECONDS:
            try:
                return self._request(texts)
            except RateLimitError:
                structlog.get_logger().warning("embedding_rate_limited", retry_in_seconds=wait)
                sleep(wait)
        return self._request(texts)

    def _request(self, texts: list[str]) -> list[list[float]]:
        response = self._client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
        return [item.embedding for item in sorted(response.data, key=lambda item: item.index)]
