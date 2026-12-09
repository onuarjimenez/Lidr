"""Camino B: extracción local de texto de PDF y Word."""

from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader

MAX_FILES = 5
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ATTACHMENT_CHARS = 60_000


class AttachmentError(Exception):
    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.status_code = status_code


def _pdf_text(data: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(BytesIO(data)).pages)


def _docx_text(data: bytes) -> str:
    document = Document(BytesIO(data))
    lines = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        lines.extend(" | ".join(cell.text for cell in row.cells) for row in table.rows)
    return "\n".join(lines)


_EXTRACTORS = {".pdf": _pdf_text, ".docx": _docx_text}


def extract_text(filename: str, data: bytes) -> str:
    extractor = _EXTRACTORS.get(Path(filename).suffix.lower())
    if extractor is None:
        raise AttachmentError(f"{filename}: solo se admiten archivos .pdf y .docx.", 415)
    if len(data) > MAX_FILE_BYTES:
        raise AttachmentError(f"{filename}: supera el tamaño máximo de 5 MB.", 413)
    try:
        text = extractor(data).strip()
    except Exception as exc:  # las librerías lanzan tipos muy variados ante archivos dañados
        raise AttachmentError(f"{filename}: no se pudo leer el archivo.") from exc
    if not text:
        raise AttachmentError(f"{filename}: no contiene texto extraíble (¿es un escaneo?).")
    return text


def with_attachments(transcript: str, files: list[tuple[str, bytes]]) -> tuple[str, int]:
    """Devuelve el texto enriquecido y los caracteres de adjuntos, truncados al máximo."""
    parts = [transcript]
    remaining = MAX_ATTACHMENT_CHARS
    for filename, data in files:
        text = extract_text(filename, data)[:remaining]
        remaining -= len(text)
        parts.append(f"--- attachment: {filename} ---\n{text}")
    return "\n\n".join(parts), MAX_ATTACHMENT_CHARS - remaining
