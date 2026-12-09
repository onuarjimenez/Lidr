"""Ingesta data/budgets_sample.json: un documento por presupuesto. Los ya cargados se omiten."""

import json
from os import getenv
from pathlib import Path

import httpx

CORPUS = Path(__file__).resolve().parents[1] / "data" / "budgets_sample.json"


def main() -> None:
    budgets = json.loads(CORPUS.read_text(encoding="utf-8"))
    with httpx.Client(base_url=getenv("ESTIMATOR_API_URL", "http://127.0.0.1:8766"), timeout=120) as client:
        for budget in budgets:
            payload = {
                "source_path": f"data/budgets_sample.json#{budget['budget_id']}",
                "document_type": "historical_budget",
                "content": budget,
            }
            response = client.post("/embeddings/ingest", json=payload)
            if response.status_code not in (200, 409):
                raise SystemExit(f"Error {response.status_code}: {response.text}")
            print(budget["budget_id"], response.json())


if __name__ == "__main__":
    main()
