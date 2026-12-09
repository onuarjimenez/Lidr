from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def test_form_submits_typed_json_and_shows_estimate(monkeypatch):
    monkeypatch.setenv("ESTIMATOR_API_URL", "http://estimator.test")
    calls = []

    def post(url, *, json, timeout):
        calls.append((url, json))
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"text": "## Resultado\nTotal: 60 h", "prompt_version": "v1"},
        )

    monkeypatch.setattr(httpx, "post", post)
    form = AppTest.from_file(APP_PATH, default_timeout=30).run()
    assert not form.exception
    form.button[0].click().run()
    assert form.error
    assert not calls

    description = "Portal para registrar y aprobar órdenes de compra."
    form.text_area[0].set_value(description)
    form.selectbox[0].select("internal_tool")
    form.selectbox[1].select("detailed")
    form.selectbox[2].select("narrative")
    form.button[0].click().run()

    assert not form.exception
    assert not form.error
    assert calls == [("http://estimator.test/estimate", {
        "description": description,
        "project_type": "internal_tool",
        "detail_level": "detailed",
        "output_format": "narrative",
    })]
    assert any("Total: 60 h" in item.value for item in form.markdown)
    assert any("v1" in item.value for item in form.caption)

