import csv
import sys

from evals.stress import report, run
from evals.stress.fixtures import build_pdfs
from test_sessions import llm  # noqa: F401  (fixture con el modelo simulado)


def test_runner_and_report_end_to_end(llm, monkeypatch, tmp_path):
    output = tmp_path / "results.csv"
    monkeypatch.setattr(sys, "argv", [
        "run", "--scenarios", "growing", "--attachment-sizes", "0,5", "--repeats", "1", "--output", str(output)
    ])
    monkeypatch.setattr(build_pdfs, "FOLDER", tmp_path)
    run.main()
    monkeypatch.setattr(report, "FOLDER", tmp_path)
    report.main()

    with output.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 6
    assert not any(row["error"] for row in rows)
    assert int(rows[3]["attachments_total_chars"]) > 4000
    assert "Costo acumulado" in (tmp_path / "REPORT.md").read_text(encoding="utf-8")
