import json
from io import BytesIO

import httpx
import pytest
from docx import Document

from app.config import Settings
from app.dependencies import get_llm, get_session_store, get_settings
from app.domain.errors import ProviderError
from app.domain.ports import LLMCompletion
from app.domain.sessions import SessionStore
from app.main import app

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FakeLLM:
    """Responde según lo que recibe, para comprobar qué llega al modelo."""

    def __init__(self) -> None:
        self.chats = []
        self.fail_extraction = False

    async def complete(self, messages, *, json_mode=False):
        if json_mode:
            if self.fail_extraction:
                raise ProviderError("fallo")
            user = messages[-1].content.split("Mensaje del usuario:")[1]
            text = json.dumps({
                "project_name": "Atlas" if "Atlas" in user else None,
                "mentioned_technologies": [t for t in ("FastAPI", "Redis") if t in user],
            })
        else:
            self.chats.append(messages)
            text = "Total: 90 h" if "SAP" in messages[-1].content else "Total: 40 h"
        return LLMCompletion(text=text, model="fake", provider="fake")


@pytest.fixture
def llm(monkeypatch):
    fake, store = FakeLLM(), SessionStore()
    overrides = {
        get_llm: lambda: fake,
        get_session_store: lambda: store,
        get_settings: lambda: Settings(_env_file=None, max_turns=6),
    }
    for dependency, replacement in overrides.items():
        monkeypatch.setitem(app.dependency_overrides, dependency, replacement)
    return fake


@pytest.fixture
async def client(llm):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http:
        yield http


async def new_session(client):
    return (await client.post("/sessions")).json()["session_id"]


async def send(client, session_id, transcript, files=None):
    return await client.post(f"/sessions/{session_id}/estimate", data={"transcript": transcript}, files=files)


def pdf_with(text: str) -> bytes:
    """PDF mínimo de una página, sin dependencias extra."""
    stream = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % xref
    return bytes(out)


def docx_with(text: str) -> bytes:
    buffer, document = BytesIO(), Document()
    document.add_paragraph(text)
    document.save(buffer)
    return buffer.getvalue()


async def test_metadata_accumulates_between_turns(client, llm):
    session_id = await new_session(client)
    await send(client, session_id, "El proyecto Atlas usa FastAPI.")
    second = await send(client, session_id, "Añade una caché con Redis.")

    assert second.json()["project_metadata"]["project_name"] == "Atlas"
    assert second.json()["project_metadata"]["mentioned_technologies"] == ["FastAPI", "Redis"]
    assert 'project_name: "Atlas"' in llm.chats[1][0].content


@pytest.mark.parametrize("name,build", [("spec.pdf", pdf_with), ("spec.docx", docx_with)])
async def test_attachment_changes_the_estimate(client, llm, name, build):
    session_id = await new_session(client)
    files = [("attachments", (name, build("Integracion obligatoria con SAP")))]

    without = await send(client, session_id, "Estima el portal de compras.")
    with_file = await send(client, session_id, "Revisa la especificacion.", files)

    assert (without.json()["text"], with_file.json()["text"]) == ("Total: 40 h", "Total: 90 h")
    assert f"--- attachment: {name} ---" in llm.chats[-1][-1].content


async def test_history_never_exceeds_max_turns(client, llm):
    session_id = await new_session(client)
    for number in range(8):
        assert (await send(client, session_id, f"Turno {number}")).status_code == 200

    last = llm.chats[-1]
    assert [m.role for m in last].count("user") == 6
    assert len(last) == 1 + 5 * 2 + 1
    assert "Turno 2" in last[1].content


async def test_extractor_failure_keeps_estimate_and_memory(client, llm):
    session_id = await new_session(client)
    await send(client, session_id, "El proyecto Atlas.")
    llm.fail_extraction = True
    response = await send(client, session_id, "Cambia el alcance.")

    assert response.status_code == 200
    assert response.json()["metadata_updated"] is False
    assert response.json()["project_metadata"]["project_name"] == "Atlas"


@pytest.mark.parametrize("name,data,status", [
    ("notas.txt", b"hola", 415),
    ("roto.pdf", b"no es un pdf", 422),
    ("enorme.pdf", b"x" * (5 * 1024 * 1024 + 1), 413),
], ids=["extension", "damaged", "too-big"])
async def test_invalid_attachments(client, llm, name, data, status):
    session_id = await new_session(client)
    response = await send(client, session_id, "Estima esto.", [("attachments", (name, data))])
    assert response.status_code == status
    assert not llm.chats


async def test_unknown_session(client):
    assert (await send(client, "no-existe", "Estima esto.")).status_code == 404


async def test_turn_observation_and_attachment_truncation(client):
    session_id = await new_session(client)
    files = [("attachments", ("largo.docx", docx_with("x" * 70_000)))]
    await send(client, session_id, "Primer turno.", files)
    await send(client, session_id, "Segundo turno.")

    snapshot = (await client.get(f"/sessions/{session_id}")).json()
    assert snapshot["last_turn"]["turn_index"] == 2
    assert snapshot["message_count"] == 4
    assert len(snapshot["last_turn"]) == 13

    other = await new_session(client)
    await send(client, other, "Con adjunto.", files)
    observed = (await client.get(f"/sessions/{other}")).json()["last_turn"]
    assert observed["attachments_total_chars"] == 60_000
