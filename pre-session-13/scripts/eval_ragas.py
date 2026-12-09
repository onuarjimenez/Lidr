"""Generates an estimate per golden query through the RAG endpoint and scores it with RAGAS.

Run from the host (RAGAS lives in the optional 'eval' dependency group, not in the service image):
    uv run --locked --group eval python scripts/eval_ragas.py
"""

import asyncio
import json
import sys
from os import getenv
from pathlib import Path

import httpx
from openai import AsyncOpenAI
from ragas.embeddings.base import embedding_factory
from ragas.llms import llm_factory
from ragas.metrics.collections import AnswerRelevancy, ContextPrecision, ContextRecall, Faithfulness

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import Settings  # noqa: E402

GOLDEN = json.loads((ROOT / "evals/retrieval/golden_set.json").read_text(encoding="utf-8"))
OUT = ROOT / "evals/generation"
METRICS = ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]


def estimate_as_text(body: dict) -> str:
    lines = [f"{line['component']}: {line['hours']:g} hours. {line['rationale']}" for line in body["estimate"]["lines"]]
    return f"{body['estimate']['summary']}\n" + "\n".join(lines) + f"\nTotal: {body['total_hours']:g} hours."


def generate_all() -> list[dict]:
    rows = []
    with httpx.Client(base_url=getenv("ESTIMATOR_API_URL", "http://127.0.0.1:8766"), timeout=180) as client:
        for case in GOLDEN:
            response = client.post("/api/v1/estimate/rag", json={"description": case["query"]})
            response.raise_for_status()
            body = response.json()
            rows.append({"id": case["id"], "question": case["query"], "answer": estimate_as_text(body),
                         "contexts": [chunk["content"] for chunk in body["retrieved_chunks"]],
                         "ground_truth": case["ground_truth"], "response": body})
    return rows


async def score(rows: list[dict], judge_model: str, api_key: str) -> None:
    client = AsyncOpenAI(api_key=api_key)
    llm = llm_factory(judge_model, client=client, max_tokens=8192)  # the default cap truncates long claim lists
    embeddings = embedding_factory("openai", model="text-embedding-3-small", client=client)
    faithfulness, relevancy = Faithfulness(llm=llm), AnswerRelevancy(llm=llm, embeddings=embeddings)
    precision, recall = ContextPrecision(llm=llm), ContextRecall(llm=llm)
    gate = asyncio.Semaphore(4)

    async def run(row: dict) -> dict:
        async with gate:
            calls = {
                "faithfulness": faithfulness.ascore(user_input=row["question"], response=row["answer"], retrieved_contexts=row["contexts"]),
                "answer_relevancy": relevancy.ascore(user_input=row["question"], response=row["answer"]),
                "context_precision": precision.ascore(user_input=row["question"], reference=row["ground_truth"], retrieved_contexts=row["contexts"]),
                "context_recall": recall.ascore(user_input=row["question"], retrieved_contexts=row["contexts"], reference=row["ground_truth"]),
            }
            results = await asyncio.gather(*calls.values(), return_exceptions=True)
            return {name: (None if isinstance(result, Exception) else result.value) for name, result in zip(calls, results)} | {
                "errors": [f"{name}: {result}" for name, result in zip(calls, results) if isinstance(result, Exception)]
            }

    for row, scores in zip(rows, await asyncio.gather(*(run(row) for row in rows))):
        row["scores"] = scores


def table(rows: list[dict]) -> str:
    def cell(value) -> str:
        return "n/a" if value is None else f"{value:.2f}"

    lines = ["| Query | Faithfulness | Answer relevancy | Context precision | Context recall |", "|---|---|---|---|---|"]
    for row in rows:
        lines.append(f"| {row['id']} | " + " | ".join(cell(row["scores"][name]) for name in METRICS) + " |")
    means = []
    for name in METRICS:
        values = [row["scores"][name] for row in rows if row["scores"][name] is not None]
        means.append(cell(sum(values) / len(values)) if values else "n/a")
    lines.append("| **Mean** | " + " | ".join(f"**{mean}**" for mean in means) + " |")
    return "\n".join(lines)


def main() -> None:
    settings = Settings()
    judge = getenv("RAGAS_JUDGE_MODEL", settings.llm_model)
    rows = generate_all()
    asyncio.run(score(rows, judge, settings.openai_api_key.get_secret_value().strip()))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "ragas_run.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    result = table(rows)
    (OUT / "ragas_table.md").write_text(f"Judge: `{judge}`; embeddings: `text-embedding-3-small`.\n\n{result}\n", encoding="utf-8")
    print(result)
    for row in rows:
        for error in row["scores"]["errors"]:
            print(f"{row['id']} {error[:300]}", file=sys.stderr)


if __name__ == "__main__":
    main()
