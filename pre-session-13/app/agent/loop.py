"""The agent loop, driven by hand: the model decides, we execute tools, observe and repeat."""

import json
from dataclasses import dataclass, field
from typing import Any

import structlog
from openai import APIError, AsyncOpenAI
from pydantic import BaseModel

from app.agent.prompt import FINAL_ESTIMATE_FORMAT, SYSTEM_PROMPT
from app.agent.tools import TOOLS, ToolContext, execute_tool

log = structlog.get_logger()
OBSERVATION_PREVIEW_CHARS = 400


class AgentError(Exception):
    pass


class FinalComponent(BaseModel):
    name: str
    estimated_hours: float
    unbudgeted: bool
    reference_budget_ids: list[str]
    notes: str


class FinalEstimate(BaseModel):
    summary: str
    components: list[FinalComponent]
    total_hours: float
    assumptions: list[str]


class TraceStep(BaseModel):
    step: int
    reasoning: str
    action: str
    observation: str


@dataclass
class AgentResult:
    estimate: FinalEstimate
    trace: list[TraceStep]
    iterations: int
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    # The final total must equal the last calculate_estimate total; None if it was never called.
    total_matches_calculation: bool | None = None
    tool_calls: dict[str, int] = field(default_factory=dict)


def format_trace(trace: list[TraceStep]) -> str:
    return "\n\n".join(
        f"STEP {item.step}\n  reasoning: {item.reasoning}\n  action: {item.action}\n  observation: {item.observation}"
        for item in trace
    )


def _reasoning_text(output: list[Any]) -> str:
    parts = [part.text for item in output if item.type == "reasoning" for part in (item.summary or [])]
    return " ".join(parts).strip() or "(the model returned no reasoning summary)"


def _describe(name: str, raw_arguments: str) -> str:
    try:
        arguments = json.loads(raw_arguments)
    except json.JSONDecodeError:
        return f"{name}({raw_arguments})"
    if name == "calculate_estimate":
        names = [component.get("name") for component in arguments.get("components", [])]
        return f"calculate_estimate(components={names})"
    return f"{name}(" + ", ".join(f"{key}={json.dumps(value, ensure_ascii=False)}" for key, value in arguments.items()) + ")"


def _summarize(name: str, result: dict[str, Any]) -> str:
    if "error" in result:
        return f"ERROR: {result['error']}"
    if name == "search_budgets":
        items = [
            f"{item['budget_id']}/{item['component_id']} {item['estimated_hours']}h (d={item['distance']})"
            for item in result["items"]
        ]
        return f"{result['count']} items: " + "; ".join(items)
    return result.get("summary", json.dumps(result)[:OBSERVATION_PREVIEW_CHARS])


class EstimationAgent:
    def __init__(self, client: AsyncOpenAI, model: str, effort: str, max_iterations: int) -> None:
        self._client = client
        self._model = model
        self._effort = effort
        self._max_iterations = max_iterations

    async def run(self, transcript: str, context: ToolContext) -> AgentResult:
        trace: list[TraceStep] = []
        counts: dict[str, int] = {}
        tokens_in = tokens_out = 0
        last_total: float | None = None
        previous_id: str | None = None
        next_input: Any = [{"role": "user", "content": f"Meeting transcript:\n\n{transcript}"}]

        for iteration in range(1, self._max_iterations + 1):
            try:
                response = await self._client.responses.create(
                    model=self._model,
                    instructions=SYSTEM_PROMPT,
                    input=next_input,
                    tools=TOOLS,
                    text={"format": FINAL_ESTIMATE_FORMAT},
                    reasoning={"effort": self._effort, "summary": "auto"},
                    previous_response_id=previous_id,
                )
            except APIError as exc:
                raise AgentError(f"OpenAI call failed at iteration {iteration}: {exc}") from exc
            tokens_in += response.usage.input_tokens
            tokens_out += response.usage.output_tokens
            previous_id = response.id
            calls = [item for item in response.output if item.type == "function_call"]

            if not calls:
                estimate = FinalEstimate.model_validate_json(response.output_text)
                matches = None if last_total is None else abs(estimate.total_hours - last_total) < 0.05
                if matches is False:
                    log.warning("agent_total_mismatch", final=estimate.total_hours, calculated=last_total)
                log.info("agent_finished", iterations=iteration, tool_calls=counts, tokens_in=tokens_in, tokens_out=tokens_out)
                return AgentResult(estimate, trace, iteration, self._model, tokens_in, tokens_out, matches, counts)

            reasoning = _reasoning_text(response.output)
            outputs = []
            for index, call in enumerate(calls):
                result = await execute_tool(context, call.name, call.arguments)
                counts[call.name] = counts.get(call.name, 0) + 1
                if call.name == "calculate_estimate" and "total_hours" in result:
                    last_total = result["total_hours"]
                trace.append(
                    TraceStep(
                        step=len(trace) + 1,
                        reasoning=reasoning if index == 0 else "(same decision as the previous step)",
                        action=_describe(call.name, call.arguments),
                        observation=_summarize(call.name, result),
                    )
                )
                log.info("agent_tool_call", iteration=iteration, tool=call.name, ok="error" not in result)
                outputs.append({"type": "function_call_output", "call_id": call.call_id, "output": json.dumps(result, ensure_ascii=False)})
            next_input = outputs

        raise AgentError(f"The agent did not finish within {self._max_iterations} iterations.")
