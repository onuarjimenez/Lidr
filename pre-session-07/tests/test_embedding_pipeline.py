import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from openai import RateLimitError

from app.embedding_pipeline import embedder as module
from app.embedding_pipeline.chunker import JSONStructuralChunker
from app.embedding_pipeline.embedder import OpenAIEmbedder
from app.embedding_pipeline.router import get_embedder
from app.embedding_pipeline.schemas import Chunk, IngestRequest
from app.main import app
from scripts.compare import cosine_similarity

SAMPLE = json.loads((Path(__file__).resolve().parents[1] / "data/budgets_sample.json").read_text(encoding="utf-8"))


class FakeClient:
    def __init__(self, rate_limits=0):
        self.calls = []
        self.rate_limits = rate_limits
        self.embeddings = self

    def create(self, model, input):
        self.calls.append(len(input))
        if self.rate_limits:
            self.rate_limits -= 1
            request = httpx.Request("POST", "https://api.openai.test")
            raise RateLimitError("limite", response=httpx.Response(429, request=request), body=None)
        data = [SimpleNamespace(index=i, embedding=[float(i), 1.0]) for i in range(len(input))]
        return SimpleNamespace(data=data[::-1])


def chunks(number):
    return [Chunk(chunk_id=str(i), text="t", metadata={}, token_count=1) for i in range(number)]


def test_sample_data_and_chunker():
    budgets = IngestRequest(budgets=SAMPLE).budgets
    result = JSONStructuralChunker().chunk(budgets)
    assert len(budgets) == 17
    assert len(result) == 60
    assert len(result) == sum(len(budget.components) for budget in budgets)
    assert result[0].chunk_id == "BUD-2024-001::AUTH-001"
    assert result[0].text.startswith("[Project: Mobile banking API")
    assert result[0].token_count > 20


def test_batches_and_keeps_order():
    client = FakeClient()
    result = OpenAIEmbedder(client).embed_many(chunks(250))
    assert client.calls == [100, 100, 50]
    assert result[101].chunk_id == "101" and result[101].embedding == [1.0, 1.0]


@pytest.mark.parametrize("failures,succeeds", [(3, True), (4, False)])
def test_rate_limit_retries(monkeypatch, failures, succeeds):
    waits = []
    monkeypatch.setattr(module, "sleep", waits.append)
    embedder = OpenAIEmbedder(FakeClient(rate_limits=failures))
    if succeeds:
        assert embedder.embed_one("hola") == [0.0, 1.0]
    else:
        with pytest.raises(RateLimitError):
            embedder.embed_one("hola")
    assert waits == [1, 2, 4]


def test_ingest_endpoint(monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_embedder, lambda: OpenAIEmbedder(FakeClient()))
    response = TestClient(app).post("/embeddings/ingest", json={"budgets": SAMPLE})
    stats = response.json()["stats"]
    assert response.status_code == 200
    assert stats["total_budgets"] == 17
    assert stats["total_chunks"] == len(response.json()["chunks"])
    assert stats["estimated_cost_usd"] == pytest.approx(stats["total_tokens"] * 0.02 / 1_000_000)


def test_cosine_similarity():
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
