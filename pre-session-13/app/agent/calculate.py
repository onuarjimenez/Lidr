"""Deterministic cost model behind the calculate_estimate tool. No LLM call."""

import statistics
from typing import Any

# Flat contingency added to every component. No hidden multipliers.
CONTINGENCY_FACTOR = 0.15


def calculate_estimate(args: dict[str, Any]) -> dict[str, Any]:
    """Cost each component from its historical reference hours, then total.

    The central value is the median: one outlier budget cannot drag the result, unlike the mean.
    A component without references is costed at 0 and flagged, never guessed.
    """
    breakdown = []
    for component in args["components"]:
        references = component["reference_amounts"]
        if references:
            hours = round(statistics.median(references) * (1 + CONTINGENCY_FACTOR), 1)
        else:
            hours = 0.0
        breakdown.append(
            {
                "name": component["name"],
                "reference_count": len(references),
                "estimated_hours": hours,
                "unbudgeted": not references,
            }
        )
    total = round(sum(item["estimated_hours"] for item in breakdown), 1)
    unbudgeted = [item["name"] for item in breakdown if item["unbudgeted"]]
    summary = f"total={total}h across {len(breakdown)} components"
    if unbudgeted:
        summary += f"; no references for: {', '.join(unbudgeted)}"
    return {"components": breakdown, "total_hours": total, "contingency": CONTINGENCY_FACTOR, "summary": summary}
