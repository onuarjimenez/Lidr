import pytest

from evals.stress.metrics import CostBudgetMetric, LatencyBudgetMetric, MemoryDriftMetric
from evals.stress.scenarios import SCENARIOS


@pytest.mark.parametrize("latency,passed", [(100, True), (4001, False), (4000, True)])
def test_latency_budget(latency, passed):
    assert LatencyBudgetMetric(4000).evaluate({"latency_ms": latency}).passed is passed


@pytest.mark.parametrize("cost,passed", [(0.001, True), (0.02, False), (0.01, True), (None, False)])
def test_cost_budget(cost, passed):
    assert CostBudgetMetric(0.01).evaluate({"cost_usd": cost}).passed is passed


@pytest.mark.parametrize("fact,passed", [("nimbus", True), ("Flutter", False), ("auditoría", True)])
def test_memory_drift(fact, passed):
    snapshot = {"summary": "", "anchors": [], "project_metadata": {"project_name": "NIMBUS", "agreed_scope": "Auditoría"}}
    assert MemoryDriftMetric(fact).evaluate(snapshot).passed is passed


def test_replaced_fact_stops_being_expected():
    expected, obsolete = SCENARIOS["contradiction"].expected_facts(9)
    assert "80000" in expected and "30000" not in expected
    assert obsolete == ["30000"]
    assert all(len(scenario.turns) == 20 for scenario in SCENARIOS.values())
