"""Tool access with least privilege, and an audit record of every agent action."""

import json
from typing import Any

import structlog
from sqlalchemy import Integer, func, select

from app.agent.calculate import calculate_estimate
from app.agent.tools import ToolContext, search_budgets
from app.db import models

log = structlog.get_logger()

# What each agent may call. An empty set means the agent only uses the model.
PRIVILEGES: dict[str, frozenset[str]] = {
    "supervisor": frozenset(),
    "requirements_extractor": frozenset(),
    "budget_searcher": frozenset({"search_budgets"}),
    "estimate_generator": frozenset({"calculate_estimate"}),
    "coherence_validator": frozenset({"validate_estimate"}),
}

MIN_COMPONENT_HOURS, MAX_COMPONENT_HOURS = 8.0, 1500.0
RANGE_MARGIN = 1.5  # a total beyond 1.5x the largest (or below 1/1.5 of the smallest) historical budget is out of range


class PrivilegeError(PermissionError):
    pass


async def historical_total_range(context: ToolContext) -> tuple[float, float] | None:
    """Smallest and largest total hours among the historical budgets."""
    hours = models.Chunk.meta["estimated_hours"].astext.cast(Integer)
    totals = select(func.sum(hours).label("total")).group_by(models.Chunk.document_id).subquery()
    row = (await context.session.execute(select(func.min(totals.c.total), func.max(totals.c.total)))).one()
    return None if row[0] is None else (float(row[0]), float(row[1]))


async def validate_estimate(context: ToolContext, arguments: dict[str, Any]) -> dict[str, Any]:
    """Deterministic guardrails over an estimate; it also derives the confidence signals."""
    estimate = arguments["estimate"]
    issues, scores = [], []
    for item in estimate["components"]:
        if item["unbudgeted"]:
            issues.append(f"No historical reference for '{item['name']}'.")
            scores.append(0.0)
            continue
        if not MIN_COMPONENT_HOURS <= item["estimated_hours"] <= MAX_COMPONENT_HOURS:
            issues.append(f"'{item['name']}' has an implausible {item['estimated_hours']} h.")
        # Closer references mean a more trustworthy number.
        scores.append(max(0.0, 1.0 - item["best_distance"]))
    confidence = round(sum(scores) / len(scores), 3) if scores else 0.0

    total = estimate["total_hours"]
    historical = await historical_total_range(context)
    out_of_range = bool(historical) and total > 0 and not historical[0] / RANGE_MARGIN <= total <= historical[1] * RANGE_MARGIN
    no_precedent = not any(not item["unbudgeted"] for item in estimate["components"])
    if not total:
        issues.append("The estimate has a total of 0 hours.")
    return {
        "issues": issues,
        "confidence": confidence,
        "out_of_range": out_of_range,
        "no_precedent": no_precedent,
        "historical_total_range": historical,
    }


class ToolBox:
    def __init__(self, context: ToolContext) -> None:
        self._context = context

    async def call(self, agent: str, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        allowed = tool in PRIVILEGES.get(agent, frozenset())
        summary = json.dumps(arguments, ensure_ascii=False, default=str)[:200]
        if not allowed:
            log.warning("agent_action_denied", agent=agent, tool=tool, input=summary)
            raise PrivilegeError(f"Agent '{agent}' is not allowed to use '{tool}'.")
        if tool == "search_budgets":
            result = await search_budgets(self._context, arguments)
        elif tool == "calculate_estimate":
            result = calculate_estimate(arguments)
        else:
            result = await validate_estimate(self._context, arguments)
        log.info("agent_action", agent=agent, tool=tool, input=summary, result=json.dumps(result, ensure_ascii=False, default=str)[:200])
        return result
