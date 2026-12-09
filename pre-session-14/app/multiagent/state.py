"""Shared blackboard of the multi-agent system: the session 13 state plus what the supervisor needs."""

import operator
from typing import Annotated, Optional, TypedDict

from app.graph.state import BudgetMatch, Component


class EstimationState(TypedDict):
    transcript: str
    requirements: list[str]
    components: list[Component]
    budget_matches: Annotated[list[BudgetMatch], operator.add]
    estimate: Optional[dict]
    validation: Optional[dict]
    confidence: Optional[float]
    status: Optional[str]
    errors: Annotated[list[str], operator.add]
    # One entry per agent run: the supervisor reads it to know who already worked.
    contributions: Annotated[list[dict], operator.add]
    # One entry per routing decision, with its reason.
    route: Annotated[list[dict], operator.add]
    review: Optional[dict]  # why the run paused for a human
    human_decision: Optional[dict]
