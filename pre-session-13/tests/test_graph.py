from types import SimpleNamespace

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.graph import nodes
from app.graph.build import build_graph
from app.graph.llm import GraphDeps
from app.graph.nodes import Components, ComponentOut, Requirements, Selection, Selections


class Script:
    """Replaces the LLM and the retrieval: returns what each node asks for."""

    def __init__(self, picks):
        self.picks = picks  # component name -> chunk ids the 'model' selects

    async def parse(self, deps, system, user, schema):
        if schema is Requirements:
            return Requirements(requirements=["orders API", "SAP sync"])
        if schema is Components:
            return Components(
                components=[
                    ComponentOut(name="Backend", category="backend", description="orders API"),
                    ComponentOut(name="SAP", category="integration", description="SAP sync"),
                ]
            )
        return Selections(selections=[Selection(component=name, chunk_ids=ids) for name, ids in self.picks.items()])


@pytest.fixture
def run(monkeypatch):
    async def rows(_session, _vector, _limit):
        chunk = SimpleNamespace(id=7, meta={"budget_id": "B1", "estimated_hours": 100}, content="Component: Orders")
        return [(chunk, 0.2)]

    monkeypatch.setattr(nodes, "vector_search", rows)
    deps = GraphDeps(None, SimpleNamespace(embed_one=lambda _text: [0.0]), None, "m")

    async def go(picks, thread_id="t1"):
        monkeypatch.setattr(nodes, "parse_structured", Script(picks).parse)
        graph = build_graph(InMemorySaver(), deps)
        initial = {"transcript": "x", "budget_matches": [], "errors": []}
        result = await graph.ainvoke(initial, {"configurable": {"thread_id": thread_id}})
        return graph, result

    return go


@pytest.mark.asyncio
async def test_all_components_referenced_ends_validated(run):
    _, result = await run({"Backend": ["7"], "SAP": ["7"]})
    assert result["status"] == "validated" and result["errors"] == []
    assert result["estimate"]["total_hours"] == 230.0  # two components, median 100 + 15% each
    assert len(result["budget_matches"]) == 2  # the accumulator kept one match per component


@pytest.mark.asyncio
async def test_missing_reference_routes_to_needs_review(run):
    _, result = await run({"Backend": ["7"], "SAP": []})
    assert result["status"] == "needs_review"
    assert result["errors"] == ["No historical reference for 'SAP'."]


@pytest.mark.asyncio
async def test_an_invented_chunk_id_is_dropped(run):
    _, result = await run({"Backend": ["7"], "SAP": ["999"]})
    assert result["status"] == "needs_review" and result["estimate"]["components"][1]["unbudgeted"] is True


@pytest.mark.asyncio
async def test_each_run_is_checkpointed_under_its_thread_id(run):
    graph, _ = await run({"Backend": ["7"], "SAP": ["7"]}, thread_id="est-42")
    snapshot = await graph.aget_state({"configurable": {"thread_id": "est-42"}})
    assert snapshot.values["status"] == "validated"
