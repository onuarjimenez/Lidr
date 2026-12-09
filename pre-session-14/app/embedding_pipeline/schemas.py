from typing import Literal

from pydantic import BaseModel, Field


class BudgetComponent(BaseModel):
    component_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    tech_stack: list[str]
    estimated_hours: int = Field(gt=0)
    complexity: Literal["low", "medium", "high"]
    dependencies: list[str] = []


class ClientMetadata(BaseModel):
    name: str = Field(min_length=1)
    sector: Literal["finance", "ecommerce", "healthcare", "industrial"]
    country: str = Field(min_length=2, max_length=2)


class Budget(BaseModel):
    budget_id: str = Field(min_length=1)
    client_metadata: ClientMetadata
    project_summary: str = Field(min_length=1)
    main_technology: str = Field(min_length=1)
    year: int = Field(ge=2000, le=2100)
    total_estimated_hours: int = Field(gt=0)
    components: list[BudgetComponent] = Field(min_length=1, max_length=100)


class Chunk(BaseModel):
    chunk_id: str
    text: str
    metadata: dict[str, str | int | list[str]]
    token_count: int


class EmbeddedChunk(Chunk):
    embedding: list[float]


class IngestRequest(BaseModel):
    source_path: str = Field(min_length=1, max_length=1000)
    document_type: str = Field(min_length=1, max_length=50)
    content: Budget


class IngestResponse(BaseModel):
    document_id: int
    chunks_created: int
    embedding_dimension: int
    ingestion_time_ms: int


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=20_000)  # admite una transcripción completa
    k: int = Field(default=5, ge=1, le=50)
    mode: Literal["vector", "hybrid"] = "vector"
    rerank: bool | None = None  # None: use RERANK_ENABLED


class SearchResult(BaseModel):
    chunk_id: int
    document_id: int
    chunk_type: str
    content: str
    distance: float
    metadata: dict


class SearchResponse(BaseModel):
    query: str
    k: int
    search_time_ms: int
    results: list[SearchResult]
