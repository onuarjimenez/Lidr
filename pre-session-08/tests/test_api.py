import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.providers import openai_provider

client = TestClient(app)
PAYLOAD = {
    "description": "Queremos un portal para aprobar solicitudes de compra.",
    "project_type": "internal_tool",
    "detail_level": "detailed",
    "output_format": "phases_table",
}


def test_estimate_sends_separate_messages_to_openai(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "gpt-6-luna")
    sdk = openai_provider.AsyncOpenAI

    def handle(request):
        body = json.loads(request.content)
        assert str(request.url) == "https://api.openai.com/v1/chat/completions"
        assert body["model"] == "gpt-6-luna"
        system, user = body["messages"]
        assert system["role"] == "system"
        assert "phases_table" in system["content"]
        assert "Lista los supuestos por fase." in system["content"]
        assert user["role"] == "user"
        assert PAYLOAD["description"] in user["content"]
        return httpx.Response(200, json={
            "id": "test",
            "object": "chat.completion",
            "created": 0,
            "model": "gpt-6-luna",
            "choices": [
                {"index": 0, "finish_reason": "stop",
                 "message": {"role": "assistant", "content": "## Estimación\nTotal: 40 h"}}
            ],
        })

    def build_client(**kwargs):
        return sdk(**kwargs, http_client=httpx.AsyncClient(transport=httpx.MockTransport(handle)))

    monkeypatch.setattr(openai_provider, "AsyncOpenAI", build_client)
    response = client.post("/estimate", json=PAYLOAD)
    assert response.status_code == 200
    assert response.json() == {"text": "## Estimación\nTotal: 40 h", "prompt_version": "v1"}


@pytest.mark.parametrize("overrides", [
    {"description": "Corto"},
    {"description": " " * 25},
    {"description": "a" * 2001},
    {"project_type": "unknown"},
    {"detail_level": "unknown"},
    {"output_format": "unknown"},
])
def test_estimate_rejects_invalid_input(overrides):
    assert client.post("/estimate", json=PAYLOAD | overrides).status_code == 422

