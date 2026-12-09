"""Genera PDF deterministas con N KB de texto y tres códigos repartidos para medir el recall."""

from datetime import datetime, timezone
from pathlib import Path

from fpdf import FPDF

FOLDER = Path(__file__).resolve().parent
SIZES_KB = (5, 20, 50, 100)
CODES = ("REQ-ALFA-17", "REQ-BETA-42", "REQ-GAMMA-93")  # al 5 %, 50 % y 95 % del texto
LINE = "El sistema debe registrar cada operacion y permitir consultarla despues por fecha.\n"


def build(size_kb: int) -> Path:
    lines = [LINE] * (size_kb * 1024 // len(LINE))
    for code, position in zip(CODES, (0.05, 0.5, 0.95)):
        lines[int(len(lines) * position)] = f"Requisito obligatorio con codigo {code}.\n"

    pdf = FPDF()
    pdf.set_creation_date(datetime(2026, 1, 1, tzinfo=timezone.utc))
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(0, 5, "".join(lines))
    path = FOLDER / f"attach_{size_kb}kb.pdf"
    pdf.output(str(path))
    return path


if __name__ == "__main__":
    for size in SIZES_KB:
        print(build(size))
