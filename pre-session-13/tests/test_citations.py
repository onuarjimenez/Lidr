import pytest
from pydantic import ValidationError

from app.prompts.loader import render_rag_prompt
from app.rag.citations import LineStatus, verify_citations
from app.rag.schemas import Estimate, EstimateLineItem, SourceReference


def source(chunk_id: str, document_id: str = "1") -> SourceReference:
    return SourceReference(chunk_id=chunk_id, document_id=document_id, evidence="Estimated hours: 150")


def grounded(component: str, *sources: SourceReference) -> EstimateLineItem:
    return EstimateLineItem(component=component, hours=100, rationale="r", grounded=True, sources=list(sources))


def no_data(component: str) -> EstimateLineItem:
    return EstimateLineItem(component=component, hours=0, rationale="Insufficient data: none", grounded=False, sources=[])


def test_a_grounded_line_needs_a_source():
    with pytest.raises(ValidationError):
        EstimateLineItem(component="x", hours=10, rationale="r", grounded=True, sources=[])


def test_a_line_without_support_cannot_carry_hours_or_sources():
    with pytest.raises(ValidationError):
        EstimateLineItem(component="x", hours=10, rationale="r", grounded=False, sources=[])
    with pytest.raises(ValidationError):
        EstimateLineItem(component="x", hours=0, rationale="r", grounded=False, sources=[source("1")])


def test_report_separates_grounded_dangling_and_insufficient_lines():
    estimate = Estimate(
        summary="s",
        lines=[grounded("auth", source("1")), grounded("payments", source("1"), source("999")), no_data("loyalty")],
    )
    report = verify_citations(estimate, {"1", "2"})
    assert [verdict.status for verdict in report.verdicts] == [
        LineStatus.GROUNDED,
        LineStatus.DANGLING_CITATION,
        LineStatus.INSUFFICIENT_DATA,
    ]
    assert report.verdicts[1].invalid_chunk_ids == ["999"]
    assert (report.grounded, report.dangling, report.insufficient_data) == (1, 1, 1)
    assert estimate.total_hours == 200


def test_a_real_chunk_under_the_wrong_document_is_dangling():
    estimate = Estimate(summary="s", lines=[grounded("auth", source("1", document_id="7"))])
    assert verify_citations(estimate, {"1"}, {"1": "3"}).dangling == 1
    assert verify_citations(estimate, {"1"}, {"1": "7"}).grounded == 1


def test_prompt_exposes_chunk_ids():
    _, user = render_rag_prompt("A shop", [{"chunk_id": "16", "document_id": "5", "budget_id": "BUD-1", "content": "Cart"}])
    assert 'chunk_id="16" document_id="5"' in user and "A shop" in user
