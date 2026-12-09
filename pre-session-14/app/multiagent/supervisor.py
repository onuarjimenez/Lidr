"""The supervisor: uses no tools, only decides who works next. Every decision is recorded."""

from typing import Literal

import logfire
from langgraph.types import Command

from app.multiagent.state import EstimationState

PIPELINE = ["requirements_extractor", "budget_searcher", "estimate_generator", "coherence_validator", "human_review_gate"]

Next = Literal["requirements_extractor", "budget_searcher", "estimate_generator", "coherence_validator", "human_review_gate", "__end__"]


def supervisor(state: EstimationState) -> Command[Next]:
    """Route to the first specialist that has not contributed yet.

    The flow here is stable, so the policy is deterministic on purpose: an LLM router would add one call per hop
    and non-deterministic routing without changing a single decision. The decision still goes to the trace and
    the state, so a smarter policy can replace this function without touching the agents.
    """
    done = {entry["agent"] for entry in state["contributions"]}
    if state.get("status"):
        goto, reason = "__end__", f"status is already '{state['status']}'"
    else:
        goto = next((agent for agent in PIPELINE if agent not in done and agent != "human_review_gate"), "human_review_gate")
        reason = f"{len(done)} of 4 specialists have contributed; next is {goto}"
    with logfire.span("supervisor decision", goto=goto, reason=reason):
        return Command(goto=goto, update={"route": [{"goto": goto, "reason": reason}]})
