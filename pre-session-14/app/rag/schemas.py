"""Output schema of the grounded estimator: every line carries the sources it was derived from."""

from typing import Self

from pydantic import BaseModel, Field, model_validator


class SourceReference(BaseModel):
    chunk_id: str  # id of the retrieved chunk supporting this line, exactly as shown in the context
    document_id: str  # historical budget document the chunk belongs to
    evidence: str  # verbatim span or figure from the source backing the line


class EstimateLineItem(BaseModel):
    component: str
    hours: float
    rationale: str
    grounded: bool  # False means there is no sufficient source data for this line
    sources: list[SourceReference]  # non-empty if and only if grounded is True

    @model_validator(mode="after")
    def _check_integrity(self) -> Self:
        if self.grounded and not self.sources:
            raise ValueError(f"Line '{self.component}' is grounded but cites no source.")
        if not self.grounded and (self.sources or self.hours != 0):
            raise ValueError(f"Line '{self.component}' has no support: it must have 0 hours and no sources.")
        return self


class Estimate(BaseModel):
    summary: str
    lines: list[EstimateLineItem]

    @property
    def total_hours(self) -> float:
        return sum(line.hours for line in self.lines)


class RetrievedChunk(BaseModel):
    chunk_id: str
    document_id: str
    budget_id: str
    content: str


class RagEstimateRequest(BaseModel):
    description: str = Field(min_length=1, max_length=20_000)
    k: int = Field(default=8, ge=1, le=50)
