from types import SimpleNamespace

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.graph.llm import GraphDeps
from app.graph.nodes import ComponentOut, Selection, Selections
from app.multiagent import agents, tools
from app.multiagent.agents import Extraction
from app.multiagent.build import build_multiagent_graph
from app.multiagent.tools import PrivilegeError, ToolBox

CONFIG = {"configurable": {"thread_id": "t1"}}


class Fakes:
    """Replaces the LLM, the search tool and the historical range."""

    def __init__(self, distance=0.2, picks=("7", "7")):
        self.distance, self.picks = distance, picks

    async def parse(self, deps, system, user, schema):
        if schema is Extraction:
            return Extraction(
                requirements=["a", "b"],
                components=[ComponentOut(name="Backend", category="backend", description="d"),
                            ComponentOut(name="SAP", category="integration", description="d")],
            )
        return Selections(selections=[Selection(component=n, chunk_ids=[c] if c else []) for n, c in zip(("Backend", "SAP"), self.picks)])

    async def search(self, context, arguments):
        item = {"chunk_id": "7", "budget_id": "B1", "component_id": "X", "estimated_hours": 100, "distance": self.distance, "content": "Component: Orders"}
        return {"items": [item], "count": 1}


@pytest.fixture
def make(monkeypatch):
    async def historical(_context):
        return (160.0, 600.0)

    def build(fakes, saver=None, threshold=0.5):
        monkeypatch.setattr(agents, "parse_structured", fakes.parse)
        monkeypatch.setattr(tools, "search_budgets", fakes.search)
        monkeypatch.setattr(tools, "historical_total_range", historical)
        deps = GraphDeps(None, None, None, "m")
        return build_multiagent_graph(saver or InMemorySaver(), deps, ToolBox(SimpleNamespace()), threshold)

    return build


INITIAL = {"transcript": "x", "budget_matches": [], "errors": [], "contributions": [], "route": []}


@pytest.mark.asyncio
async def test_confident_estimate_skips_the_pause_and_routes_through_every_specialist(make):
    # two components of 115 h each (230 h total) sit inside the historical range and have close references
    result = await make(Fakes(distance=0.2)).ainvoke(INITIAL, CONFIG)
    assert "__interrupt__" not in result and result["status"] == "validated"
    assert [step["goto"] for step in result["route"]] == [
        "requirements_extractor", "budget_searcher", "estimate_generator", "coherence_validator", "human_review_gate"
    ]
    assert result["confidence"] == 0.8


@pytest.mark.asyncio
async def test_low_confidence_pauses_and_resumes_from_the_checkpoint_in_a_new_graph(make):
    saver = InMemorySaver()
    paused = await make(Fakes(distance=0.8, picks=("7", "")), saver).ainvoke(INITIAL, CONFIG)
    review = paused["__interrupt__"][0].value
    assert "low_confidence_estimate" in review["reasons"] and review["confidence"] < 0.5

    # a fresh graph object over the same saver: the state comes only from the checkpoint
    graph = make(Fakes(), saver)
    assert (await graph.aget_state(CONFIG)).next == ("human_review_gate",)
    done = await graph.ainvoke(Command(resume={"decision": "approve"}), CONFIG)
    assert done["status"] == "approved_by_human" and done["human_decision"]["decision"] == "approve"


@pytest.mark.asyncio
async def test_a_human_can_adjust_or_reject(make):
    for decision, expected in (({"decision": "adjust", "component_hours": {"SAP": 300}}, "adjusted_by_human"), ({"decision": "reject"}, "rejected")):
        saver = InMemorySaver()
        await make(Fakes(distance=0.8, picks=("7", "")), saver).ainvoke(INITIAL, CONFIG)
        done = await make(Fakes(), saver).ainvoke(Command(resume=decision), CONFIG)
        assert done["status"] == expected
        if expected == "adjusted_by_human":
            assert done["estimate"]["total_hours"] == 115.0 + 300 and done["estimate"]["components"][1]["unbudgeted"] is False


@pytest.mark.asyncio
async def test_no_precedent_pauses_even_with_high_threshold_off(make):
    paused = await make(Fakes(picks=("", "")), threshold=0.0).ainvoke(INITIAL, CONFIG)
    assert paused["__interrupt__"][0].value["reasons"] == ["no_precedent_in_historical_budgets"]


@pytest.mark.asyncio
async def test_agents_cannot_use_tools_outside_their_privilege():
    box = ToolBox(SimpleNamespace())
    for agent, tool in (("requirements_extractor", "search_budgets"), ("supervisor", "calculate_estimate"), ("budget_searcher", "calculate_estimate")):
        with pytest.raises(PrivilegeError):
            await box.call(agent, tool, {})
