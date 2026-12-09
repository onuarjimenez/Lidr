from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_session
from app.embedding_pipeline.router import get_embedder
from app.main import app
from app.rag import router as rag_router
from app.rag.generator import Generated, GenerationError
from app.rag.schemas import Estimate, EstimateLineItem, SourceReference


class FakeGenerator:
    error = False

    async def generate(self, description, chunks):
        if self.error:
            raise GenerationError("boom")
        line = EstimateLineItem(
            component="catalog",
            hours=100,
            rationale="r",
            grounded=True,
            sources=[SourceReference(chunk_id="999", document_id="1", evidence="x")],  # invented on purpose
        )
        return Generated(Estimate(summary="s", lines=[line]), "m", 10, 5, None)


@pytest.fixture
def client(monkeypatch):
    chunk = SimpleNamespace(id=1, document_id=1, meta={"budget_id": "BUD-1"}, content="Cart")

    async def rows(*_args):
        return [(chunk, 0.1)]

    generator = FakeGenerator()
    monkeypatch.setattr(rag_router, "vector_search", rows)
    monkeypatch.setitem(app.dependency_overrides, get_session, lambda: None)
    monkeypatch.setitem(app.dependency_overrides, get_embedder, lambda: SimpleNamespace(embed_one=lambda _: [0.0]))
    monkeypatch.setitem(app.dependency_overrides, rag_router.get_generator, lambda: generator)
    return TestClient(app), generator


def test_dangling_citation_is_reported_with_the_request_id(client):
    http, _ = client
    response = http.post("/api/v1/estimate/rag", json={"description": "a shop"}, headers={"x-request-id": "req-1"})
    body = response.json()
    assert response.status_code == 200 and body["request_id"] == "req-1"
    assert body["citation_report"]["dangling"] == 1 and body["citation_report"]["verdicts"][0]["invalid_chunk_ids"] == ["999"]
    assert body["retrieved_chunks"][0]["chunk_id"] == "1"


def test_generation_failure_is_a_502(client):
    http, generator = client
    generator.error = True
    assert http.post("/api/v1/estimate/rag", json={"description": "a shop"}).status_code == 502
