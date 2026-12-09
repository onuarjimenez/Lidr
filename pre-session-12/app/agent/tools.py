"""Tool definitions (flat Responses API schemas, strict) and their executors."""

import json
from dataclasses import dataclass
from typing import Any

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import Integer
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.calculate import calculate_estimate
from app.db import models
from app.embedding_pipeline.embedder import OpenAIEmbedder
from app.retrieval.search import vector_search

SECTORS = ["finance", "ecommerce", "healthcare", "industrial"]
MAX_RESULTS = 5

TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "name": "search_budgets",
        "description": (
            "Search the archive of historical software budgets for work similar to ONE component or requirement. "
            "Call it once per component, with a short technical description in English "
            "(for example 'SAP ERP integration with IDoc mapping and retries'), not with the whole meeting. "
            "Returns up to 5 budget items, each with the hours that were actually estimated for it "
            "(estimated_hours), its budget_id, sector, year and a distance (lower means more similar). "
            "Check that the returned items really match the component before using their hours: "
            "if none do, search again with different wording or tell the user there is no reference."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Technical description of a single component."},
                "filters": {
                    "type": ["object", "null"],
                    "description": "Optional restrictions. Use null to search the whole archive.",
                    "properties": {
                        "sector": {
                            "type": ["string", "null"],
                            "enum": [*SECTORS, None],
                            "description": "Only budgets of this client sector, or null.",
                        },
                        "from_year": {
                            "type": ["integer", "null"],
                            "description": "Only budgets from this year onwards, or null.",
                        },
                    },
                    "required": ["sector", "from_year"],
                    "additionalProperties": False,
                },
            },
            "required": ["query", "filters"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "calculate_estimate",
        "description": (
            "Compute the effort in hours for a set of components from their historical reference hours. "
            "Pass every component you want costed, each with the estimated_hours values taken from "
            "search_budgets results that match it. It applies a fixed contingency and returns the hours per "
            "component and the total. A component with an empty reference_amounts list is costed at 0 and "
            "flagged as unbudgeted: that means you still need a reference for it. "
            "Do the arithmetic with this tool, never by hand."
        ),
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "components": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string", "description": "Component name."},
                            "reference_amounts": {
                                "type": "array",
                                "items": {"type": "number"},
                                "description": "Historical hours of the matching budget items. Empty if none found.",
                            },
                        },
                        "required": ["name", "reference_amounts"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["components"],
            "additionalProperties": False,
        },
    },
]


@dataclass
class ToolContext:
    session: AsyncSession
    embedder: OpenAIEmbedder


async def search_budgets(context: ToolContext, arguments: dict[str, Any]) -> dict[str, Any]:
    conditions = []
    filters = arguments.get("filters") or {}
    if filters.get("sector"):
        conditions.append(models.Chunk.meta["client_sector"].astext == filters["sector"])
    if filters.get("from_year") is not None:
        conditions.append(models.Chunk.meta["year"].astext.cast(Integer) >= filters["from_year"])
    vector = await run_in_threadpool(context.embedder.embed_one, arguments["query"])
    rows = await vector_search(context.session, vector, MAX_RESULTS, conditions)
    items = [
        {
            "chunk_id": str(chunk.id),
            "budget_id": chunk.meta.get("budget_id"),
            "component_id": chunk.meta.get("component_id"),
            "sector": chunk.meta.get("client_sector"),
            "year": chunk.meta.get("year"),
            "estimated_hours": chunk.meta.get("estimated_hours"),
            "distance": round(distance, 4),
            "content": chunk.content,
        }
        for chunk, distance in rows
    ]
    return {"items": items, "count": len(items)}


async def execute_tool(context: ToolContext, name: str, raw_arguments: str) -> dict[str, Any]:
    """Run one tool call. Errors come back as data so the model can correct itself."""
    try:
        arguments = json.loads(raw_arguments)
        if name == "search_budgets":
            return await search_budgets(context, arguments)
        if name == "calculate_estimate":
            return calculate_estimate(arguments)
        return {"error": f"Unknown tool '{name}'."}
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        return {"error": f"Invalid arguments for {name}: {exc}"}
