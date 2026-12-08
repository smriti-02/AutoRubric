from typing import TypedDict, Optional, Any
from autorubric.contracts import (
    JobStatus, Rubric, Token, Proposition, Candidate,
    Classification, CriticVerdict, ScoreResult
)

class PipelineState(TypedDict, total=False):
    job_id: Optional[str]
    doc_id: str
    rubric: Rubric
    rubric_metadata: Optional[dict[str, Any]]
    pdf_bytes: bytes
    tokens: list[Token]
    propositions: list[Proposition]
    candidates: list[Candidate]
    primary_classifications: Optional[list[Classification]]
    classifications: list[Classification]
    verdicts: list[CriticVerdict]
    score: Optional[ScoreResult]
    enriched_score_data: Optional[dict[str, Any]]
    criterion_feedback: Optional[dict[str, str]]
    groq_evidence_quotes: Optional[dict[str, str]]
    evaluator_provenance: Optional[dict[str, Any]]
    verification_records: Optional[dict[str, Any]]
    verification_status: Optional[str]
    annotated_pdf: Optional[bytes]
    status: JobStatus
    error: Optional[str]
    audit_bundle: Optional[dict]
