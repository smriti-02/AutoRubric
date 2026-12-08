import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

from autorubric.contracts import EvalPair, JobStatus
from autorubric.core.errors import PermanentError
from autorubric.evaluator.classifier import (
    classify,
    classify_with_provenance,
    inspect_checkpoint,
    model_info,
)
from autorubric.evaluator.groq_evaluator import evaluate_submission_with_groq
from autorubric.pipeline.nodes import node_extract, node_score
from autorubric.contracts import Rubric


def test_checkpoint_inspection_detects_architecture_mismatch(tmp_path):
    """Real checkpoint dir with DebertaV2 config but mismatched/missing weights must report weights_present=False."""
    info = inspect_checkpoint()
    # In this checkout, config.json is deberta-v2 while model.safetensors is bert-384 (or absent on fresh clone)
    assert info["architecture"] == "DebertaV2ForSequenceClassification"
    assert info["weights_present"] is False
    assert info["weights_compatible"] is False
    assert info["checkpoint_error"]

    meta_only = tmp_path / "meta_only"
    meta_only.mkdir()
    (meta_only / "config.json").write_text(json.dumps({"model_type": "deberta-v2", "hidden_size": 768}), encoding="utf-8")
    meta_info = inspect_checkpoint(str(meta_only))
    assert meta_info["weights_present"] is False
    assert "Only config/tokenizer" in meta_info["checkpoint_error"]


def test_classifier_does_not_route_groq_to_mock(monkeypatch):
    monkeypatch.setenv("EVALUATOR_BACKEND", "groq")
    pair = EvalPair(prop_id="p1", criterion_id="c1", proposition_text="A", criterion_text="B")
    with pytest.raises(ValueError, match="Unknown evaluator backend"):
        classify([pair])


def test_classify_with_provenance_identifies_mock(monkeypatch):
    monkeypatch.setenv("EVALUATOR_BACKEND", "mock")
    pair = EvalPair(
        prop_id="p1",
        criterion_id="c1",
        proposition_text="Chloroplasts absorb sunlight.",
        criterion_text="Chloroplasts absorb sunlight.",
    )
    results, prov = classify_with_provenance([pair])
    assert len(results) == 1
    assert prov["actual_evaluator"] == "heuristic_mock"
    assert prov["fallback_used"] is False


@pytest.mark.asyncio
async def test_groq_evaluator_fails_loudly_without_api_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.setenv("EVALUATOR_ALLOW_MOCK_FALLBACK", "false")
    rubric = Rubric.model_validate({
        "id": "r1",
        "title": "Bio",
        "max_score": 2.0,
        "credit_map": {"FULL_CREDIT": 1.0, "PARTIAL_CREDIT": 0.5, "NO_CREDIT": 0.0, "MISCONCEPTION": 0.0},
        "criteria": [{"id": "c1", "description": "Mentions chlorophyll", "weight": 2.0, "depends_on": []}],
    })
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        await evaluate_submission_with_groq("Plants contain chlorophyll.", rubric, api_key="")


def test_node_extract_fails_clearly_on_zero_tokens():
    image_only = Path(__file__).parents[2] / "fixtures" / "extraction" / "image_only.pdf"
    state = {"job_id": "job-empty", "doc_id": "doc-empty", "pdf_bytes": image_only.read_bytes()}
    with pytest.raises(PermanentError, match="No readable text"):
        node_extract(state)


def test_node_score_enriches_feedback_and_evidence():
    from autorubric.contracts import Proposition, BBox, Classification, CriticVerdict, Label

    rubric = Rubric.model_validate({
        "id": "r1",
        "title": "Photosynthesis",
        "max_score": 4.0,
        "credit_map": {"FULL_CREDIT": 1.0, "PARTIAL_CREDIT": 0.5, "NO_CREDIT": 0.0, "MISCONCEPTION": 0.0},
        "criteria": [
            {"id": "c1", "description": "Mentions chloroplasts", "weight": 2.0, "depends_on": []},
            {"id": "c2", "description": "Explains oxygen release", "weight": 2.0, "depends_on": ["c1"]},
        ],
    })
    p1 = Proposition(
        id="p1",
        doc_id="doc1",
        text="Plants use oxygen release during photolysis.",
        token_ids=["t1"],
        page=1,
        bboxes=[BBox(x=10, y=20, w=100, h=12, page=1)],
    )
    c1 = Classification(id="cls_1", prop_id="p1", criterion_id="c1", label=Label.NO_CREDIT, confidence=0.9)
    c2 = Classification(id="cls_2", prop_id="p1", criterion_id="c2", label=Label.FULL_CREDIT, confidence=0.95)
    v1 = CriticVerdict(classification_id="cls_1", trusted=True, reason="ok", flags=[])
    v2 = CriticVerdict(classification_id="cls_2", trusted=True, reason="ok", flags=[])

    out = node_score({
        "doc_id": "doc1",
        "rubric": rubric,
        "rubric_metadata": {"question": "Describe photosynthesis."},
        "propositions": [p1],
        "classifications": [c1, c2],
        "verdicts": [v1, v2],
    })
    enriched = out["enriched_score_data"]
    assert enriched["question"] == "Describe photosynthesis."
    assert enriched["per_criterion"][1]["capped"] is True
    assert enriched["per_criterion"][1]["weight"] == 2.0
    assert enriched["per_criterion"][1]["criterion_description"] == "Explains oxygen release"
    assert "capped at PARTIAL_CREDIT" in enriched["per_criterion"][1]["feedback"]
    assert enriched["per_criterion"][1]["evidence_text"] == p1.text
