import tiktoken

from app.embedding_pipeline.schemas import Budget, BudgetComponent, Chunk

EMBEDDING_MODEL = "text-embedding-3-small"


class JSONStructuralChunker:
    """Un componente de un presupuesto es un chunk. Sin solapamiento ni cortes por tamaño."""

    def __init__(self) -> None:
        self._encoding = tiktoken.encoding_for_model(EMBEDDING_MODEL)

    def chunk(self, budgets: list[Budget]) -> list[Chunk]:
        return [self._build(budget, component) for budget in budgets for component in budget.components]

    def _build(self, budget: Budget, component: BudgetComponent) -> Chunk:
        sector = budget.client_metadata.sector
        # El contexto del presupuesto va delante para que el componente no lo pierda.
        text = "\n".join([
            f"[Project: {budget.project_summary}]",
            f"[Client sector: {sector} | Year: {budget.year} | Main tech: {budget.main_technology}]",
            f"Component: {component.name}",
            f"Description: {component.description}",
            f"Tech stack: {', '.join(component.tech_stack)}",
            f"Complexity: {component.complexity}",
            f"Estimated hours: {component.estimated_hours}",
        ])
        return Chunk(
            chunk_id=f"{budget.budget_id}::{component.component_id}",
            text=text,
            metadata={
                "budget_id": budget.budget_id,
                "component_id": component.component_id,
                "client_sector": sector,
                "main_technology": budget.main_technology,
                "year": budget.year,
                "complexity": component.complexity,
                "estimated_hours": component.estimated_hours,
                "technologies": component.tech_stack,
            },
            token_count=len(self._encoding.encode(text)),
        )
