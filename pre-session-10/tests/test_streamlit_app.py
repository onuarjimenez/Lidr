from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def test_conversation_keeps_session_and_resets(monkeypatch):
    monkeypatch.setenv("ESTIMATOR_API_URL", "http://estimator.test")
    urls = []
    ids = iter(["uno", "dos"])

    def post(url, **kwargs):
        urls.append(url)
        body = (
            {"session_id": next(ids)}
            if url.endswith("/sessions")
            else {"text": "Total: 60 h", "project_metadata": {"project_name": "Atlas"}, "metadata_updated": True}
        )
        return httpx.Response(200, request=httpx.Request("POST", url), json=body)

    def click(label):
        next(button for button in page.button if button.label == label).click().run()

    monkeypatch.setattr(httpx, "post", post)
    page = AppTest.from_file(APP_PATH, default_timeout=30).run()
    page.text_area[0].set_value("Portal Atlas para aprobar compras.")
    click("Enviar")

    assert not page.exception
    assert not page.error
    assert urls == ["http://estimator.test/sessions", "http://estimator.test/sessions/uno/estimate"]
    assert page.session_state["metadata"] == {"project_name": "Atlas"}

    click("Nueva conversación")
    assert page.session_state["session_id"] == "dos"
    assert page.session_state["turns"] == []
