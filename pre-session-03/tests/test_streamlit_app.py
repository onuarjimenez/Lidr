import json

import httpx
from streamlit.testing.v1 import AppTest

from app.application.estimate_project import build_system_prompt

from test_api import ROOT, mock_openai


def test_chat_streams_and_retains_history(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    transcriptions = []

    def handle(request):
        payload = json.loads(request.content)
        system, user = payload["messages"]
        assert system == {"role": "system", "content": build_system_prompt()}
        assert user["role"] == "user"
        assert payload["stream"] is True
        assert payload["stream_options"] == {"include_usage": True}
        transcriptions.append(user["content"])

        def chunk(content=None, finish=None, usage=None):
            return {
                "id": "test",
                "object": "chat.completion.chunk",
                "created": 0,
                "model": "gpt-6-luna",
                "choices": [
                    {"index": 0, "delta": {"content": content}, "finish_reason": finish}
                ],
                "usage": usage,
            }

        events = [
            chunk("## Estimación"),
            chunk("\n\n- Diseño: 12 h"),
            chunk(finish="stop", usage={
                "prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120,
            }),
        ]
        body = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            text=body + "data: [DONE]\n\n",
        )

    mock_openai(monkeypatch, handle)
    chat = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=20).run()
    assert not chat.exception

    for transcription in ("Un portal de citas", "Una tienda en línea"):
        chat.chat_input[0].set_value(transcription).run()
        assert not chat.exception
        assert not chat.error

    assert transcriptions == ["Un portal de citas", "Una tienda en línea"]
    assert len(chat.chat_message) == 4
    assert chat.session_state["messages"][1][1] == "## Estimación\n\n- Diseño: 12 h"
    assert chat.session_state["messages"][3][1] == chat.session_state["messages"][1][1]
    assert chat.sidebar.metric[0].value == "100"
    assert chat.sidebar.metric[1].value == "20"


def test_chat_shows_provider_error(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    mock_openai(
        monkeypatch,
        lambda request: httpx.Response(401, json={"error": {"message": "Clave inválida"}}),
    )
    chat = AppTest.from_file(ROOT / "streamlit_app.py", default_timeout=20).run()
    chat.chat_input[0].set_value("Un portal de citas").run()
    assert not chat.exception
    assert chat.error[0].value == "OpenAI no pudo completar la estimación."

