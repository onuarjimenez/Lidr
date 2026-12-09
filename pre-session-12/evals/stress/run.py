"""Ejecuta los escenarios y escribe una fila por turno.

La observación se lee de GET /sessions/{id}: evita analizar logs y sirve igual
en proceso (TestClient) o por HTTP.
"""

import argparse
import csv
from pathlib import Path

import httpx

from evals.stress.fixtures.build_pdfs import CODES, build
from evals.stress.metrics import CostBudgetMetric, LatencyBudgetMetric, MemoryDriftMetric
from evals.stress.scenarios import SCENARIOS, Scenario

OBSERVED = [
    "turn_index", "session_id", "enriched_transcript_chars", "attachments_total_chars",
    "messages_in_window", "anchors_count", "summary_chars", "tokens_in", "tokens_out",
    "cost_usd", "latency_ms", "cache_hit_kind", "last_resolved_tier",
]
COLUMNS = ["scenario", "attachment_kb", "repeat", *OBSERVED, "latency_budget", "cost_budget",
           "facts_expected", "memory_recall", "obsolete_present", "attachment_recall", "error"]


def evaluate(scenario: Scenario, turn: int, snapshot: dict) -> dict:
    expected, obsolete = scenario.expected_facts(turn)
    recalled = [MemoryDriftMetric(fact).evaluate(snapshot).score for fact in expected]
    return {
        "facts_expected": len(expected),
        "memory_recall": sum(recalled) / len(recalled) if recalled else "",
        "obsolete_present": sum(MemoryDriftMetric(fact).evaluate(snapshot).passed for fact in obsolete),
    }


def run_conversation(client, scenario: Scenario, size_kb: int, args, pdf: Path | None):
    session_id = client.post("/sessions").raise_for_status().json()["session_id"]
    for turn, transcript, _ in scenario.turns[: args.turns]:
        data, files = {"transcript": transcript}, None
        if turn == 1 and pdf:
            data["transcript"] += " Cita en la respuesta los códigos de requisito del adjunto."
            files = [("attachments", (pdf.name, pdf.read_bytes(), "application/pdf"))]
        response = client.post(f"/sessions/{session_id}/estimate", data=data, files=files)
        if response.status_code != 200:
            yield {"turn_index": turn, "session_id": session_id,
                   "error": f"{response.status_code} {response.text[:200]}"}
            return

        snapshot = client.get(f"/sessions/{session_id}").raise_for_status().json()
        observation = snapshot["last_turn"]
        row = observation | evaluate(scenario, turn, snapshot)
        row["latency_budget"] = LatencyBudgetMetric(args.latency_budget_ms).evaluate(observation).score
        row["cost_budget"] = CostBudgetMetric(args.cost_budget_usd).evaluate(observation).score
        if turn == 1 and pdf:
            answer = response.json()["text"].casefold()
            row["attachment_recall"] = sum(code.casefold() in answer for code in CODES) / len(CODES)
        yield row


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--http", help="URL del servicio; sin ella se ejecuta en proceso")
    parser.add_argument("--scenarios", default="growing,pivot,contradiction")
    parser.add_argument("--attachment-sizes", default="0,5,20,50,100")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--turns", type=int, default=3, help="turnos por conversación (1 a 20)")
    parser.add_argument("--latency-budget-ms", type=int, default=4000)
    parser.add_argument("--cost-budget-usd", type=float, default=0.01)
    parser.add_argument("--output", type=Path, default=Path("evals/stress/results.csv"))
    parser.add_argument("--append", action="store_true", help="añadir al CSV existente")
    parser.add_argument("--dry-run", action="store_true", help="solo contar las llamadas, sin ejecutar")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    scenarios = [SCENARIOS[name] for name in args.scenarios.split(",")]
    sizes = [int(size) for size in args.attachment_sizes.split(",")]
    turns = len(scenarios) * len(sizes) * args.repeats * args.turns
    print(f"{turns} turnos, {2 * turns} llamadas al modelo")
    if args.dry_run:
        return

    if args.http:
        client = httpx.Client(base_url=args.http, timeout=180)
    else:
        from fastapi.testclient import TestClient

        from app.main import app

        client = TestClient(app)

    append = args.append and args.output.exists()
    with client, args.output.open("a" if append else "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, COLUMNS, restval="")
        if not append:
            writer.writeheader()
        for scenario in scenarios:
            for size in sizes:
                pdf = build(size) if size else None
                for repeat in range(1, args.repeats + 1):
                    for row in run_conversation(client, scenario, size, args, pdf):
                        writer.writerow({"scenario": scenario.name, "attachment_kb": size, "repeat": repeat} | row)
                        handle.flush()
                        if row.get("error", "").startswith("503"):
                            raise SystemExit("Falta OPENAI_API_KEY: se detiene la ejecución.")
                    print(f"{scenario.name} {size} KB, repetición {repeat}: terminada")


if __name__ == "__main__":
    main()
