"""Métricas binarias y deterministas sobre `turn_observed` y el snapshot de la sesión.

Viven aparte porque dependen de esas estructuras y no existe un framework de evals previo.
"""

import json
from dataclasses import dataclass


@dataclass(frozen=True)
class MetricResult:
    name: str
    score: float
    passed: bool
    details: str


def _result(name: str, passed: bool, details: str) -> MetricResult:
    return MetricResult(name, float(passed), passed, details)


class LatencyBudgetMetric:
    def __init__(self, budget_ms: int) -> None:
        self._budget = budget_ms

    def evaluate(self, observation: dict) -> MetricResult:
        value = observation["latency_ms"]
        return _result("latency_budget", value <= self._budget, f"{value} ms / {self._budget} ms")


class CostBudgetMetric:
    def __init__(self, budget_usd: float) -> None:
        self._budget = budget_usd

    def evaluate(self, observation: dict) -> MetricResult:
        value = observation["cost_usd"]
        passed = value is not None and value <= self._budget
        return _result("cost_budget", passed, f"{value} USD / {self._budget} USD")


class MemoryDriftMetric:
    FIELDS = {"summary": "summary", "anchors": "anchors", "metadata": "project_metadata"}

    def __init__(self, fact: str, where: tuple[str, ...] = ("summary", "anchors", "metadata")) -> None:
        self._fact = fact
        self._where = where

    def evaluate(self, session_snapshot: dict) -> MetricResult:
        fact = self._fact.casefold()
        found = [
            place
            for place in self._where
            if fact in json.dumps(session_snapshot.get(self.FIELDS[place]) or "", ensure_ascii=False).casefold()
        ]
        return _result("memory_drift", bool(found), f"{self._fact}: {', '.join(found) or 'ausente'}")
