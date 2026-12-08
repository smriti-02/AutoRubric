"""AI-assisted rubric generation service using a configured LLM provider.

Kept strictly separate from the student grading evaluator so rubric drafting
never mixes with grading model inference or student submission data.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional, Protocol

import httpx
from pydantic import BaseModel, Field, field_validator

from autorubric.contracts.rubric import CreditMap
from autorubric.evaluator.groq_evaluator import get_endpoint_and_models, get_groq_api_key
from autorubric.nlp.compiler import compile_rubric

logger = logging.getLogger(__name__)


class RubricGenerationError(RuntimeError):
    """Raised when the LLM rubric generation provider is unavailable or fails."""


class RubricGenerationValidationError(ValueError):
    """Raised when generated rubric output fails deterministic validation rules."""


class GenerateRubricInput(BaseModel):
    title: str = Field(..., min_length=1)
    subject: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)
    reference_answer: str = Field(..., min_length=1)
    total_marks: float = Field(..., gt=0)

    @field_validator("title", "subject", "question", "reference_answer")
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace")
        return cleaned


class RubricGeneratorProvider(Protocol):
    provider_name: str

    async def generate_raw(self, req: GenerateRubricInput) -> Dict[str, Any]:
        """Return parsed JSON dictionary and model metadata from the LLM provider."""
        ...


def _build_rubric_generation_prompts(req: GenerateRubricInput) -> tuple[str, str]:
    system_prompt = (
        "You are an expert academic assessment designer creating a transparent, criterion-based "
        "marking rubric strictly from the professor's question and ideal/reference answer.\n\n"
        "RUBRIC DESIGN RULES:\n"
        "1. Cover all important concepts present in the ideal/reference answer.\n"
        "2. Avoid duplicate or overlapping criteria.\n"
        f"3. Allocate ALL {req.total_marks} marks across the criteria. The sum of criterion weights MUST equal {req.total_marks} exactly.\n"
        "4. Write clear, understandable, independently gradable criterion descriptions.\n"
        "5. Identify specific expected facts, formulas, explanations, or concepts in expected_concepts.\n"
        "6. Phrase criteria to allow equivalent correct student explanations rather than demanding verbatim phrasing.\n"
        "7. Do not allocate marks for irrelevant filler or concepts unsupported by the question or ideal answer.\n"
        "8. Only add depends_on edges when a later criterion genuinely builds on an earlier criterion; never make every criterion depend on every other criterion.\n"
        "9. Assign unique sequential criterion IDs (c1, c2, c3, ...), each with a positive numeric weight.\n\n"
        "Return ONLY a valid JSON object matching this schema:\n"
        "{\n"
        '  "criteria": [\n'
        "    {\n"
        '      "id": "c1",\n'
        '      "name": "Short criterion heading",\n'
        '      "description": "Clear, independently gradable description of what earns credit (allowing equivalent phrasing)",\n'
        '      "expected_concepts": ["specific concept or fact 1", "specific concept or fact 2"],\n'
        '      "weight": 2.0,\n'
        '      "depends_on": []\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    user_prompt = (
        f"ASSESSMENT TITLE: {req.title}\n"
        f"SUBJECT: {req.subject}\n"
        f"TOTAL MARKS: {req.total_marks}\n\n"
        f"EXAM QUESTION(S):\n\"\"\"\n{req.question}\n\"\"\"\n\n"
        f"IDEAL / REFERENCE ANSWER:\n\"\"\"\n{req.reference_answer}\n\"\"\"\n\n"
        f"Design the marking rubric JSON so the criterion weights sum strictly to {req.total_marks}."
    )
    return system_prompt, user_prompt


def _extract_json_object(raw_content: str) -> Dict[str, Any]:
    if not isinstance(raw_content, str) or not raw_content.strip():
        raise RubricGenerationValidationError("Provider returned empty response instead of JSON.")
    text = raw_content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RubricGenerationValidationError(f"Generated output is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise RubricGenerationValidationError("Generated JSON root must be an object.")
    return parsed


def validate_generated_rubric_output(
    raw_output: str | Dict[str, Any],
    req: GenerateRubricInput,
    *,
    provider_name: str = "groq",
    model_name: str = "unknown",
) -> Dict[str, Any]:
    """Deterministically validate generated rubric output before returning a draft preview."""
    parsed = _extract_json_object(raw_output) if isinstance(raw_output, str) else raw_output
    if not isinstance(parsed, dict):
        raise RubricGenerationValidationError("Generated provider payload must be a JSON object.")

    raw_criteria = parsed.get("criteria")
    if not isinstance(raw_criteria, list) or len(raw_criteria) == 0:
        raise RubricGenerationValidationError("Generated rubric must contain at least one criterion.")

    normalized_criteria: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    total_allocated = 0.0

    for idx, raw_item in enumerate(raw_criteria):
        if not isinstance(raw_item, dict):
            raise RubricGenerationValidationError(f"Criterion at index {idx} must be an object.")

        cid = raw_item.get("id")
        if not isinstance(cid, str) or not cid.strip():
            raise RubricGenerationValidationError(f"Criterion at index {idx} has missing or empty 'id'.")
        cid = cid.strip()
        if cid in seen_ids:
            raise RubricGenerationValidationError(f"Duplicate criterion id: {cid!r}")
        seen_ids.add(cid)

        name = str(raw_item.get("name") or "").strip()
        description = raw_item.get("description")
        if not isinstance(description, str) or not description.strip():
            raise RubricGenerationValidationError(f"Criterion {cid!r} has an empty description.")
        description = description.strip()

        raw_concepts = raw_item.get("expected_concepts", [])
        if raw_concepts is None:
            raw_concepts = []
        if not isinstance(raw_concepts, list):
            raise RubricGenerationValidationError(f"Criterion {cid!r} expected_concepts must be a list.")
        expected_concepts = [str(x).strip() for x in raw_concepts if str(x).strip()]

        weight = raw_item.get("weight")
        if isinstance(weight, bool) or not isinstance(weight, (int, float)):
            raise RubricGenerationValidationError(f"Criterion {cid!r} has non-numeric weight: {weight!r}")
        weight_f = round(float(weight), 4)
        if weight_f <= 0:
            raise RubricGenerationValidationError(f"Criterion {cid!r} must have positive weight, got {weight_f}.")
        total_allocated += weight_f

        depends_on = raw_item.get("depends_on", [])
        if depends_on is None:
            depends_on = []
        if not isinstance(depends_on, list):
            raise RubricGenerationValidationError(f"Criterion {cid!r} depends_on must be a list.")

        normalized_criteria.append({
            "id": cid,
            "name": name or cid,
            "description": description,
            "expected_concepts": expected_concepts,
            "weight": weight_f,
            "depends_on": [str(d).strip() for d in depends_on if str(d).strip()],
        })

    if abs(total_allocated - float(req.total_marks)) > 1e-4:
        raise RubricGenerationValidationError(
            f"Generated criterion weights sum to {round(total_allocated, 4)}, "
            f"which does not equal total_marks ({req.total_marks})."
        )

    compile_payload = {
        "id": "preview",
        "title": req.title,
        "criteria": [
            {
                "id": c["id"],
                "description": c["description"],
                "weight": c["weight"],
                "depends_on": c["depends_on"],
            }
            for c in normalized_criteria
        ],
        "credit_map": CreditMap().model_dump(),
        "max_score": float(req.total_marks),
    }
    try:
        compile_rubric(compile_payload)
    except ValueError as exc:
        raise RubricGenerationValidationError(str(exc)) from exc

    return {
        "title": req.title,
        "subject": req.subject,
        "question": req.question,
        "reference_answer": req.reference_answer,
        "max_score": float(req.total_marks),
        "provider": provider_name,
        "model": model_name,
        "criteria": normalized_criteria,
    }


class GroqRubricGeneratorProvider:
    """Rubric generator using the configured Groq / Grok OpenAI-compatible chat endpoint."""

    provider_name = "groq"

    def __init__(self, api_key: Optional[str] = None) -> None:
        self.api_key = api_key

    async def generate_raw(self, req: GenerateRubricInput) -> Dict[str, Any]:
        key = self.api_key if self.api_key is not None else get_groq_api_key()
        if not key:
            raise RubricGenerationError(
                "AI rubric generation requires a configured Groq API key (GROQ_API_KEY). "
                "Configure GROQ_API_KEY in the backend environment or create the rubric manually."
            )

        endpoint, candidate_models = get_endpoint_and_models(key)
        system_prompt, user_prompt = _build_rubric_generation_prompts(req)
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": candidate_models[0] if candidate_models else "llama-3.3-70b-versatile",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2,
            "max_tokens": 2048,
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = None
                chosen_model = payload["model"]
                for model_name in candidate_models:
                    payload["model"] = model_name
                    chosen_model = model_name
                    try:
                        resp = await client.post(endpoint, headers=headers, json=payload)
                        if resp.status_code == 200:
                            break
                        logger.warning(
                            "Rubric generation API %s with model %s: %s",
                            resp.status_code,
                            model_name,
                            resp.text[:300],
                        )
                    except Exception as ex:
                        logger.warning("Rubric generation request failed with model %s: %s", model_name, ex)

                if not resp or resp.status_code != 200:
                    err_detail = f"{resp.status_code}: {resp.text[:300]}" if resp is not None else "no response"
                    raise RubricGenerationError(
                        f"Groq rubric generation failed across configured models ({err_detail})."
                    )

                body = resp.json()
        except RubricGenerationError:
            raise
        except Exception as exc:
            raise RubricGenerationError(f"Groq rubric generation request failed: {exc}") from exc

        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RubricGenerationValidationError("Provider response missing choices[0].message.content.") from exc

        parsed = _extract_json_object(content)
        return {
            "payload": parsed,
            "model": chosen_model,
        }


def get_rubric_generator_provider() -> RubricGeneratorProvider:
    configured = os.environ.get("RUBRIC_GENERATOR_PROVIDER", "groq").strip().lower()
    if configured in ("groq", "grok"):
        return GroqRubricGeneratorProvider()
    raise RubricGenerationError(
        f"Unsupported RUBRIC_GENERATOR_PROVIDER={configured!r}. Supported providers: 'groq'."
    )


async def generate_rubric_draft(
    req: GenerateRubricInput,
    provider: Optional[RubricGeneratorProvider] = None,
) -> Dict[str, Any]:
    """Generate and validate a rubric draft without persisting it."""
    active_provider = provider or get_rubric_generator_provider()
    raw_result = await active_provider.generate_raw(req)
    if not isinstance(raw_result, dict):
        raise RubricGenerationValidationError("Provider returned malformed response envelope.")

    raw_payload = raw_result.get("payload", raw_result)
    model_name = str(raw_result.get("model") or "unknown")
    provider_name = getattr(active_provider, "provider_name", "groq")

    return validate_generated_rubric_output(
        raw_payload,
        req,
        provider_name=provider_name,
        model_name=model_name,
    )
