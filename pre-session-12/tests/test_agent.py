import json
from types import SimpleNamespace

import pytest

from app.agent.calculate import calculate_estimate
from app.agent.loop import AgentError, EstimationAgent
from app.agent.tools import TOOLS, ToolContext


def test_calculate_uses_median_with_contingency_and_flags_missing_references():
    result = calculate_estimate(
        {"components": [{"name": "a", "reference_amounts": [100, 200, 1000]}, {"name": "b", "reference_amounts": []}]}
    )
    assert result["components"][0]["estimated_hours"] == 230.0  # median 200 + 15%
    assert result["components"][1] == {"name": "b", "reference_count": 0, "estimated_hours": 0.0, "unbudgeted": True}
    assert result["total_hours"] == 230.0 and "no references for: b" in result["summary"]


def test_tools_are_flat_strict_schemas():
    def check(schema):
        if schema.get("type") == "object" or "object" in schema.get("type", []):
            assert schema["additionalProperties"] is False
            assert set(schema["required"]) == set(schema["properties"])  # strict mode: every key required
            for child in schema["properties"].values():
                check(child)
        if schema.get("type") == "array":
            check(schema["items"])

    for tool in TOOLS:
        assert tool["type"] == "function" and tool["strict"] is True and "function" not in tool
        assert tool["description"]
        check(tool["parameters"])


def response(output, text=""):
    return SimpleNamespace(
        id=f"resp_{id(output)}", output=output, output_text=text, usage=SimpleNamespace(input_tokens=10, output_tokens=5)
    )


def reasoning(text):
    return SimpleNamespace(type="reasoning", summary=[SimpleNamespace(text=text)])


def call(name, arguments, call_id):
    return SimpleNamespace(type="function_call", name=name, arguments=json.dumps(arguments), call_id=call_id)


FINAL = json.dumps(
    {"summary": "s", "components": [{"name": "auth", "estimated_hours": 138.0, "unbudgeted": False,
                                      "reference_budget_ids": ["B1"], "notes": ""}], "total_hours": 138.0, "assumptions": []}
)


class ScriptedClient:
    """Plays a fixed sequence of responses and records what the loop sends back."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []
        self.responses = SimpleNamespace(create=self._create)

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self._responses.pop(0)


@pytest.mark.asyncio
async def test_loop_executes_tools_chains_calls_and_records_the_trace(monkeypatch):
    async def fake_search(context, arguments):
        return {"count": 1, "items": [{"budget_id": "B1", "component_id": "AUTH-1", "estimated_hours": 120.0, "distance": 0.1}]}

    monkeypatch.setattr("app.agent.tools.search_budgets", fake_search)
    client = ScriptedClient(
        [
            response([reasoning("Auth first."), call("search_budgets", {"query": "auth", "filters": None}, "c1")]),
            response([call("calculate_estimate", {"components": [{"name": "auth", "reference_amounts": [120.0]}]}, "c2")]),
            response([], FINAL),
        ]
    )
    result = await EstimationAgent(client, "m", "medium", 5).run("transcript", ToolContext(None, None))

    assert result.iterations == 3 and result.tool_calls == {"search_budgets": 1, "calculate_estimate": 1}
    assert result.total_matches_calculation is True and result.estimate.total_hours == 138.0
    assert [step.step for step in result.trace] == [1, 2]
    assert result.trace[0].reasoning == "Auth first." and result.trace[0].action.startswith("search_budgets(query=")
    # the tool result goes back with the same call_id, chained on the previous response
    second = client.calls[1]
    assert second["input"][0]["call_id"] == "c1" and second["input"][0]["type"] == "function_call_output"
    assert second["previous_response_id"].startswith("resp_")


@pytest.mark.asyncio
async def test_loop_stops_at_the_iteration_limit():
    forever = [response([call("calculate_estimate", {"components": []}, f"c{i}")]) for i in range(3)]
    with pytest.raises(AgentError, match="did not finish"):
        await EstimationAgent(ScriptedClient(forever), "m", "medium", 3).run("t", ToolContext(None, None))


@pytest.mark.asyncio
async def test_bad_arguments_come_back_as_an_error_observation():
    client = ScriptedClient([response([call("calculate_estimate", {"wrong": 1}, "c1")]), response([], FINAL)])
    result = await EstimationAgent(client, "m", "medium", 3).run("t", ToolContext(None, None))
    assert result.trace[0].observation.startswith("ERROR: Invalid arguments")
    assert "error" in client.calls[1]["input"][0]["output"]
