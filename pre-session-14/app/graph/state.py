"""Typed shared state of the estimation graph."""

import operator
from typing import Annotated, Optional, TypedDict


class Component(TypedDict):
    name: str
    category: str
    description: str  # short technical description, used as the search query


class BudgetMatch(TypedDict):
    component: str
    reference_budget_id: str
    amount: float  # hours recorded in the historical budget item
    chunk_id: str
    distance: float
    summary: str


class EstimationState(TypedDict):
    transcript: str
    requirements: list[str]
    components: list[Component]
    # Accumulator field: grows as each component is searched.
    budget_matches: Annotated[list[BudgetMatch], operator.add]
    estimate: Optional[dict]
    status: Optional[str]  # "validated" | "needs_review"
    errors: Annotated[list[str], operator.add]
