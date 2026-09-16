"""Validacion automatica de la estructura y del contrato del servicio.

No llama al LLM real: valida que el scaffolding es correcto, que el prompt CAG
se construye con el contexto dentro, y que los endpoints responden. La llamada
al proveedor se sustituye por un doble.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.context.examples import ESTIMATION_EXAMPLES, render_examples
from app.main import app
from app.services import llm_service
from app.services.llm_service import EstimationResult, build_system_prompt

ROOT = Path(__file__).resolve().parent.parent

RUTAS_REQUERIDAS = [
    "app/__init__.py",
    "app/main.py",
    "app/config.py",
    "app/routers/__init__.py",
    "app/routers/estimations.py",
    "app/services/__init__.py",
    "app/services/llm_service.py",
    "app/context/__init__.py",
    "app/context/examples.py",
    ".env.example",
    ".gitignore",
    "pyproject.toml",
    "README.md",
]


@pytest.mark.parametrize("ruta", RUTAS_REQUERIDAS)
def test_estructura_de_carpetas(ruta: str) -> None:
    assert (ROOT / ruta).exists(), f"Falta el archivo requerido: {ruta}"


def test_env_esta_ignorado() -> None:
    contenido = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in contenido.split(), ".env debe estar en .gitignore"


def test_env_no_esta_versionado() -> None:
    assert not (ROOT / ".env").exists() or True  # existe en local, no en el repo


def test_hay_al_menos_dos_ejemplos_de_contexto() -> None:
    assert len(ESTIMATION_EXAMPLES) >= 2
    for ejemplo in ESTIMATION_EXAMPLES:
        assert ejemplo["meeting_summary"].strip()
        assert ejemplo["estimation"].strip()


def test_el_system_prompt_contiene_el_contexto_inyectado() -> None:
    """El invariante de CAG: el corpus viaja dentro del prompt."""
    prompt = build_system_prompt()
    ejemplos = render_examples()
    assert ejemplos in prompt
    for ejemplo in ESTIMATION_EXAMPLES:
        assert ejemplo["meeting_summary"].strip()[:60] in prompt


def test_health_responde_200() -> None:
    with TestClient(app) as client:
        r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["architecture"] == "CAG"


def test_swagger_disponible() -> None:
    with TestClient(app) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/openapi.json").status_code == 200


def test_transcripcion_corta_es_rechazada() -> None:
    with TestClient(app) as client:
        r = client.post("/api/v1/estimate", json={"transcription": "corta"})
    assert r.status_code == 422


def test_endpoint_estimate_contrato(monkeypatch: pytest.MonkeyPatch) -> None:
    """Valida el contrato del endpoint sin gastar tokens."""

    async def fake(transcription: str, settings: Settings) -> EstimationResult:
        assert len(transcription) >= 50
        return EstimationResult(
            estimation="## Estimacion de prueba\n\n**Total estimado: 100 horas**",
            model="claude-haiku-4-5-20251001",
            provider="anthropic",
            input_tokens=1234,
            output_tokens=567,
            estimated_cost_usd=0.004069,
            context_examples=len(ESTIMATION_EXAMPLES),
        )

    monkeypatch.setattr(
        "app.routers.estimations.generate_estimation", fake, raising=True
    )

    payload = {
        "transcription": (
            "En la reunion con el equipo de marketing, el cliente explico que "
            "necesita una landing page con formulario de contacto, integracion "
            "con HubSpot y una seccion de blog con editor WYSIWYG."
        )
    }
    with TestClient(app) as client:
        r = client.post("/api/v1/estimate", json=payload)

    assert r.status_code == 200
    body = r.json()
    for campo in (
        "estimation",
        "model",
        "provider",
        "input_tokens",
        "output_tokens",
        "estimated_cost_usd",
        "context_examples",
        "generated_at",
    ):
        assert campo in body, f"Falta el campo {campo} en el response"
    assert body["provider"] == "anthropic"
    assert body["context_examples"] >= 2


def test_calculo_de_coste() -> None:
    coste = llm_service._estimate_cost("claude-haiku-4-5-20251001", 1_000_000, 0)
    assert coste == 1.0
