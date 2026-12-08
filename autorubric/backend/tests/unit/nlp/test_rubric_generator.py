import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import ValidationError

from autorubric.nlp.rubric_generator import (
    GenerateRubricInput,
    GroqRubricGeneratorProvider,
    RubricGenerationError,
    RubricGenerationValidationError,
    generate_rubric_draft,
    validate_generated_rubric_output,
)


def _sample_input() -> GenerateRubricInput:
    return GenerateRubricInput(
        title="Operating Systems Quiz 1",
        subject="Operating Systems",
        question="Define a process and a thread, compare them, and explain context switching.",
        reference_answer=(
            "A process is an independent program in execution with its own isolated address space and PCB. "
            "A thread is the smallest unit of CPU execution inside a process sharing its address space. "
            "Comparing them: processes are isolated and heavier to create, while threads share memory and are lightweight. "
            "Context switching saves the CPU state of the running process or thread into its control block and restores the next."
        ),
        total_marks=10.0,
    )


def _sample_valid_model_json() -> dict:
    return {
        "criteria": [
            {
                "id": "c1",
                "name": "Process definition and characteristics",
                "description": "Defines a process as a program in execution with isolated memory and PCB.",
                "expected_concepts": ["program in execution", "isolated address space", "PCB"],
                "weight": 2.0,
                "depends_on": [],
            },
            {
                "id": "c2",
                "name": "Thread definition and characteristics",
                "description": "Defines a thread as a lightweight execution unit sharing process memory.",
                "expected_concepts": ["unit of CPU execution", "shared address space"],
                "weight": 2.0,
                "depends_on": [],
            },
            {
                "id": "c3",
                "name": "Process versus thread comparison",
                "description": "Compares isolation, memory sharing, and creation overhead between processes and threads.",
                "expected_concepts": ["memory isolation vs sharing", "overhead"],
                "weight": 3.0,
                "depends_on": ["c1", "c2"],
            },
            {
                "id": "c4",
                "name": "Context switching explanation",
                "description": "Explains saving and restoring CPU registers/state during scheduling switches.",
                "expected_concepts": ["save CPU state", "restore next context"],
                "weight": 3.0,
                "depends_on": [],
            },
        ]
    }


def test_input_validation_missing_question_and_ideal_answer():
    with pytest.raises(ValidationError):
        GenerateRubricInput(
            title="OS Quiz",
            subject="OS",
            question="   ",
            reference_answer="Some ideal answer",
            total_marks=10,
        )

    with pytest.raises(ValidationError):
        GenerateRubricInput(
            title="OS Quiz",
            subject="OS",
            question="What is a process?",
            reference_answer="",
            total_marks=10,
        )


@pytest.mark.asyncio
async def test_missing_api_key_fails_loudly(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    from autorubric.core.config import config

    monkeypatch.setattr(config, "GROQ_API_KEY", "")

    provider = GroqRubricGeneratorProvider()
    with pytest.raises(RubricGenerationError, match="GROQ_API_KEY"):
        await generate_rubric_draft(_sample_input(), provider=provider)


@pytest.mark.asyncio
async def test_invalid_provider_http_response_raises(monkeypatch):
    req = _sample_input()
    provider = GroqRubricGeneratorProvider(api_key="gsk_test_key")

    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "Internal Server Error"

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("autorubric.nlp.rubric_generator.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(RubricGenerationError, match="failed across configured models"):
            await generate_rubric_draft(req, provider=provider)


@pytest.mark.asyncio
async def test_successful_rubric_generation_with_mocked_provider():
    req = _sample_input()

    class MockProvider:
        provider_name = "groq"

        async def generate_raw(self, _req: GenerateRubricInput) -> dict:
            return {"payload": _sample_valid_model_json(), "model": "llama-3.3-70b-versatile"}

    draft = await generate_rubric_draft(req, provider=MockProvider())
    assert draft["title"] == req.title
    assert draft["subject"] == req.subject
    assert draft["question"] == req.question
    assert draft["reference_answer"] == req.reference_answer
    assert draft["max_score"] == 10.0
    assert draft["provider"] == "groq"
    assert len(draft["criteria"]) == 4
    assert sum(c["weight"] for c in draft["criteria"]) == pytest.approx(10.0)


def test_validate_rejects_invalid_json():
    with pytest.raises(RubricGenerationValidationError, match="not valid JSON"):
        validate_generated_rubric_output("{invalid json", _sample_input())


def test_validate_rejects_duplicate_criterion_ids():
    bad = _sample_valid_model_json()
    bad["criteria"][1]["id"] = "c1"
    with pytest.raises(RubricGenerationValidationError, match="Duplicate criterion id"):
        validate_generated_rubric_output(bad, _sample_input())


def test_validate_rejects_empty_criterion_description():
    bad = _sample_valid_model_json()
    bad["criteria"][0]["description"] = "   "
    with pytest.raises(RubricGenerationValidationError, match="empty description"):
        validate_generated_rubric_output(bad, _sample_input())


def test_validate_rejects_nonpositive_weights():
    bad = _sample_valid_model_json()
    bad["criteria"][0]["weight"] = 0
    bad["criteria"][1]["weight"] = 4.0
    with pytest.raises(RubricGenerationValidationError, match="positive weight"):
        validate_generated_rubric_output(bad, _sample_input())


def test_validate_rejects_incorrect_total_marks():
    bad = _sample_valid_model_json()
    bad["criteria"][0]["weight"] = 1.0  # sum becomes 9.0 != 10.0
    with pytest.raises(RubricGenerationValidationError, match="does not equal total_marks"):
        validate_generated_rubric_output(json.dumps(bad), _sample_input())
