"""Post-generation check: every cited chunk must have been in the context given to the LLM."""

from enum import StrEnum

import structlog
from pydantic import BaseModel, computed_field

from app.rag.schemas import Estimate

log = structlog.get_logger()


class LineStatus(StrEnum):
    GROUNDED = "grounded"
    DANGLING_CITATION = "dangling_citation"
    INSUFFICIENT_DATA = "insufficient_data"


class LineVerdict(BaseModel):
    component: str
    status: LineStatus
    invalid_chunk_ids: list[str] = []


class CitationReport(BaseModel):
    verdicts: list[LineVerdict]

    def _count(self, status: LineStatus) -> int:
        return sum(verdict.status is status for verdict in self.verdicts)

    @computed_field
    @property
    def grounded(self) -> int:
        return self._count(LineStatus.GROUNDED)

    @computed_field
    @property
    def dangling(self) -> int:
        return self._count(LineStatus.DANGLING_CITATION)

    @computed_field
    @property
    def insufficient_data(self) -> int:
        return self._count(LineStatus.INSUFFICIENT_DATA)


def verify_citations(
    estimate: Estimate,
    retrieved_chunk_ids: set[str],
    chunk_documents: dict[str, str] | None = None,
) -> CitationReport:
    """Flag any line whose cited chunk_id was never in the retrieved context.

    When chunk_documents (chunk_id -> document_id) is given, a source that names the wrong
    document for a real chunk is also treated as dangling.
    """
    verdicts = []
    for line in estimate.lines:
        if not line.grounded:
            verdicts.append(LineVerdict(component=line.component, status=LineStatus.INSUFFICIENT_DATA))
            continue
        invalid = [
            source.chunk_id
            for source in line.sources
            if source.chunk_id not in retrieved_chunk_ids
            or (chunk_documents is not None and chunk_documents.get(source.chunk_id) != source.document_id)
        ]
        status = LineStatus.DANGLING_CITATION if invalid else LineStatus.GROUNDED
        verdicts.append(LineVerdict(component=line.component, status=status, invalid_chunk_ids=invalid))

    report = CitationReport(verdicts=verdicts)
    # A dangling citation is a quality failure, so it is logged as a warning.
    emit = log.warning if report.dangling else log.info
    emit(
        "citation_report",
        grounded=report.grounded,
        dangling=report.dangling,
        insufficient_data=report.insufficient_data,
        dangling_components=[v.component for v in verdicts if v.status is LineStatus.DANGLING_CITATION],
    )
    return report
