import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.context.examples import ESTIMATION_EXAMPLES
from app.main import app
from app.providers import openai_provider

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


@pytest.fixture(autouse=True)
def configure_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "gpt-6-luna")


def test_project_layout():
    for path in (
        "app/main.py",
        "app/config.py",
        "app/domain/ports.py",
        "app/application/estimate_project.py",
        "app/context/examples.py",
        "app/providers/openai_provider.py",
        "app/routers/estimations.py",
        ".env.example",
        "README.md",
        "transcripcion.txt",
    ):
        assert (ROOT / path).is_file(), f"Falta {path}"
    assert ".env" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert len(ESTIMATION_EXAMPLES) >= 2


def test_health_and_docs():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    assert "/api/v1/estimate" in client.get("/openapi.json").json()["paths"]


def test_empty_transcription():
    assert client.post("/api/v1/estimate", json={"transcription": "   "}).status_code == 422


def test_key_missing(monkeypatch, tmp_path):
    from app.config import Settings
    from app.dependencies import get_settings

    monkeypatch.delenv("OPENAI_API_KEY")
    monkeypatch.setitem(
        app.dependency_overrides, get_settings, lambda: Settings(_env_file=tmp_path / ".env")
    )
    response = client.post("/api/v1/estimate", json={"transcription": "Una app de reservas"})
    assert response.status_code == 503


def mock_openai(monkeypatch, handler):
    original_client = openai_provider.AsyncOpenAI

    def build_client(**kwargs):
        return original_client(
            **kwargs, http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
        )

    monkeypatch.setattr(openai_provider, "AsyncOpenAI", build_client)


def test_estimation_sends_cag_context(monkeypatch):
    transcription = (ROOT / "transcripcion.txt").read_text(encoding="utf-8").strip()
    estimation = "## Estimación\n- Integración con HubSpot: 12 h"

    def handle(request):
        assert str(request.url) == "https://api.openai.com/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-key"
        payload = json.loads(request.content)
        system, user = payload["messages"]
        assert payload["model"] == "gpt-6-luna"
        assert system["role"] == "system"
        for example in ESTIMATION_EXAMPLES:
            assert example["meeting_summary"] in system["content"]
            assert example["estimation"] in system["content"]
        assert user == {"role": "user", "content": transcription}
        return httpx.Response(
            200,
            json={
                "id": "test-completion",
                "object": "chat.completion",
                "created": 0,
                "model": "gpt-6-luna",
                "choices": [
                    {"index": 0, "finish_reason": "stop",
                     "message": {"role": "assistant", "content": estimation}}
                ],
            },
        )

    mock_openai(monkeypatch, handle)
    response = client.post("/api/v1/estimate", json={"transcription": transcription})
    assert response.status_code == 200
    assert response.json() == {
        "estimation": estimation,
        "model": "gpt-6-luna",
        "provider": "openai",
    }


def test_provider_error(monkeypatch):
    mock_openai(
        monkeypatch,
        lambda request: httpx.Response(401, json={"error": {"message": "Credencial inválida"}}),
    )
    response = client.post("/api/v1/estimate", json={"transcription": "Un portal de citas"})
    assert response.status_code == 502
    assert response.json() == {"detail": "OpenAI no pudo generar la estimación."}

