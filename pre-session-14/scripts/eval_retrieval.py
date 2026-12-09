"""Runs the four retrieval configurations against the golden set: precision@5 and latency."""

import json
from os import getenv
from pathlib import Path
from statistics import median

import httpx

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = json.loads((ROOT / "evals/retrieval/golden_set.json").read_text(encoding="utf-8"))
CONFIGS = {"A": ("vector", False), "B": ("hybrid", False), "C": ("vector", True), "D": ("hybrid", True)}
K = 5
REPEATS = 5


def precision(results: list[dict], relevant: list[str]) -> float:
    return sum(item["metadata"]["budget_id"] in relevant for item in results) / K


def main() -> None:
    with httpx.Client(base_url=getenv("ESTIMATOR_API_URL", "http://127.0.0.1:8766"), timeout=900) as client:

        def search(query: str, mode: str, rerank: bool) -> dict:
            response = client.post("/search", json={"query": query, "k": K, "mode": mode, "rerank": rerank})
            response.raise_for_status()
            return response.json()

        search(GOLDEN[0]["query"], "hybrid", True)  # warm-up: model download and load are not measured
        table, detail = [], []
        for name, (mode, rerank) in CONFIGS.items():
            scores, latencies = [], []
            for case in GOLDEN:
                runs = [search(case["query"], mode, rerank) for _ in range(REPEATS)]
                latencies += [run["search_time_ms"] for run in runs]
                results = runs[0]["results"]
                scores.append(precision(results, case["relevant_budget_ids"]))
                found = ", ".join(f"{r['metadata']['budget_id'][-3:]}:{r['metadata']['component_id']}" for r in results)
                detail.append(f"{name} {case['id']} P@5={scores[-1]:.1f}  {found}")
            per_query = " | ".join(f"{score:.1f}" for score in scores)
            table.append(
                f"| {name} | {mode} | {'yes' if rerank else 'no'} | {per_query} | "
                f"**{sum(scores) / len(scores):.2f}** | {median(latencies):.0f} |"
            )
    print("| Config | Search | Rerank | Q1 | Q2 | Q3 | Q4 | Q5 | Mean P@5 | Median ms |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    print("\n".join(table))
    print("\n" + "\n".join(detail))


if __name__ == "__main__":
    main()
