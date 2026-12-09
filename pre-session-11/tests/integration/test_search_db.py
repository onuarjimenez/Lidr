"""Pruebas contra PostgreSQL real. Los embeddings son simulados."""

import json
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from openai import OpenAIError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.db.session import get_session
from app.embedding_pipeline.router import get_embedder, get_reranker
from app.embedding_pipeline.schemas import EmbeddedChunk
from app.main import app

URL = os.getenv("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL.endswith("_test"), reason="requiere TEST_DATABASE_URL terminada en _test")

ROOT = Path(__file__).resolve().parents[2]
BUDGET = json.loads((ROOT / "data/budgets_sample.json").read_text(encoding="utf-8"))[0]
COMPONENTS = len(BUDGET["components"])


def vector(content: str) -> list[float]:
    """Dos direcciones: la autenticación apunta a un eje y el resto a otro."""
    axis = 0 if "authentication" in content.lower() else 1
    return [1.0 if index == axis else 0.0 for index in range(1536)]


class FakeEmbedder:
    fail = False

    def embed_one(self, content):
        return vector(content)

    def embed_many(self, chunks):
        if self.fail:
            raise OpenAIError("fallo")
        return [EmbeddedChunk(**chunk.model_dump(), embedding=vector(chunk.text.split("Component:")[1])) for chunk in chunks]


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    config = Config(str(ROOT / "alembic.ini"))
    command.upgrade(config, "head")
    command.check(config)  # los modelos coinciden con la migración
    engine = create_async_engine(URL, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def session():
        async with factory() as current:
            yield current

    async def clean():
        async with engine.begin() as connection:
            await connection.execute(text("TRUNCATE documents RESTART IDENTITY CASCADE"))

    embedder = FakeEmbedder()
    monkeypatch.setitem(app.dependency_overrides, get_session, session)
    monkeypatch.setitem(app.dependency_overrides, get_embedder, lambda: embedder)
    with TestClient(app) as client:
        client.portal.call(clean)
        yield client, embedder
        client.portal.call(clean)


def ingest(client):
    payload = {"source_path": "data/b.json", "document_type": "historical_budget", "content": BUDGET}
    return client.post("/embeddings/ingest", json=payload)


def test_ingest_search_and_duplicate(api):
    client, _ = api
    first = ingest(client).json()
    assert first["chunks_created"] == COMPONENTS and first["embedding_dimension"] == 1536

    duplicate = ingest(client)
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "Document already ingested", "document_id": first["document_id"]}

    results = client.post("/search", json={"query": "authentication service", "k": 5}).json()["results"]
    distances = [round(item["distance"], 4) for item in results]
    assert len(results) == min(5, COMPONENTS)
    assert distances == sorted(distances) and distances[0] == 0.0 and distances[-1] == 1.0
    assert "OAuth 2.0 authentication" in results[0]["content"]
    assert results[0]["metadata"]["technologies"] == ["ruby_on_rails", "postgresql", "redis"]


def test_embedding_failure_leaves_nothing(api):
    client, embedder = api
    embedder.fail = True
    assert ingest(client).status_code == 500
    embedder.fail = False
    assert ingest(client).status_code == 200  # no quedó el documento a medias


class FakeReranker:
    """Prefers the ledger component, so reordering is observable."""

    seen = 0

    def rerank(self, query, candidates, *, top_n, text_of):
        self.seen = len(candidates)
        return sorted(candidates, key=lambda c: "Transaction ledger" not in text_of(c))[:top_n]


def test_hybrid_and_rerank(api, monkeypatch):
    client, _ = api
    ingest(client)
    reranker = FakeReranker()
    monkeypatch.setitem(app.dependency_overrides, get_reranker, lambda: reranker)

    def search(**options):
        body = {"query": "authentication ledger notifications", "k": 2, **options}
        response = client.post("/search", json=body)
        assert response.status_code == 200, response.text
        return response.json()["results"]

    hybrid = search(mode="hybrid")
    assert len(hybrid) == 2 and reranker.seen == 0
    reranked = search(mode="hybrid", rerank=True)
    assert reranker.seen == COMPONENTS and "Transaction ledger" in reranked[0]["content"]
