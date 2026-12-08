from __future__ import annotations

from datetime import datetime, timezone
import json
import uuid
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List, Union

from fastapi import APIRouter, Depends, HTTPException, Body
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select

from ..deps import get_current_user
from autorubric.contracts import Rubric
from autorubric.contracts.rubric import Criterion, CreditMap
from autorubric.core.config import config
from autorubric.core.db import AsyncSessionLocal, RubricModel
from autorubric.core.security import decode_access_token
from autorubric.nlp.compiler import compile_rubric
from autorubric.nlp.rubric_generator import (
    GenerateRubricInput,
    RubricGenerationError,
    RubricGenerationValidationError,
    generate_rubric_draft,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# Optional auth scheme for read and creation operations
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)


def get_optional_user(token: Optional[str] = Depends(oauth2_scheme_optional)) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        return {"username": payload.get("sub")}
    except Exception:
        return None


# In-memory store for fast lookup and fallback
_rubrics: Dict[str, Rubric] = {}
_rubric_metadata: Dict[str, Dict[str, str]] = {}


def _serialize_rubric_with_meta(
    rubric: Rubric,
    meta: Optional[Dict[str, Any]] = None,
    *,
    is_valid: bool = True,
    validation_error: Optional[str] = None,
) -> Dict[str, Any]:
    out = rubric.model_dump()
    m = meta or _rubric_metadata.get(rubric.id, {})
    if m.get("question"):
        out["question"] = m["question"]
    if m.get("reference_answer"):
        out["reference_answer"] = m["reference_answer"]
    if m.get("subject"):
        out["subject"] = m["subject"]
    if m.get("created_at"):
        out["created_at"] = m["created_at"]
    if isinstance(m.get("criterion_details"), dict):
        details = m["criterion_details"]
        for c in out.get("criteria", []):
            extra = details.get(c["id"])
            if isinstance(extra, dict):
                if extra.get("name"):
                    c["name"] = extra["name"]
                if isinstance(extra.get("expected_concepts"), list):
                    c["expected_concepts"] = extra["expected_concepts"]
    out["is_valid"] = is_valid
    if validation_error:
        out["validation_error"] = validation_error
    return out


def _extract_meta(data: Dict[str, Any]) -> Dict[str, Any]:
    criterion_details: Dict[str, Any] = {}
    for c in data.get("criteria", []) or []:
        if isinstance(c, dict) and c.get("id"):
            detail: Dict[str, Any] = {}
            if isinstance(c.get("name"), str) and c["name"].strip():
                detail["name"] = c["name"].strip()
            if isinstance(c.get("expected_concepts"), list):
                detail["expected_concepts"] = [
                    str(x).strip() for x in c["expected_concepts"] if str(x).strip()
                ]
            if detail:
                criterion_details[str(c["id"])] = detail
    return {
        "question": str(data.get("question") or "").strip(),
        "reference_answer": str(data.get("reference_answer") or "").strip(),
        "subject": str(data.get("subject") or "").strip(),
        "created_at": str(data.get("created_at") or "").strip(),
        "criterion_details": criterion_details,
    }


def is_valid_rubric_data(data: Dict[str, Any]) -> tuple[bool, Optional[str]]:
    try:
        compile_rubric(data)
        return True, None
    except ValueError as exc:
        return False, str(exc)


@router.get("")
async def list_rubrics(current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)) -> List[Dict[str, Any]]:
    rubric_map: Dict[str, Dict[str, Any]] = {
        rid: _serialize_rubric_with_meta(r) for rid, r in _rubrics.items()
    }
    try:
        async with AsyncSessionLocal() as session:
            stmt = select(RubricModel)
            db_rubrics = (await session.execute(stmt)).scalars().all()
            for r in db_rubrics:
                if r.data and isinstance(r.data, dict):
                    valid, val_err = is_valid_rubric_data(r.data)
                    meta = _extract_meta(r.data)
                    try:
                        validated = Rubric.model_validate(r.data)
                        rubric_map[r.id] = _serialize_rubric_with_meta(
                            validated,
                            meta,
                            is_valid=valid,
                            validation_error=val_err,
                        )
                    except Exception:
                        rubric_map[r.id] = {
                            "id": r.id,
                            "title": r.title or str(r.data.get("title") or "Invalid Rubric"),
                            "criteria": r.data.get("criteria") if isinstance(r.data.get("criteria"), list) else [],
                            "max_score": r.data.get("max_score", 0),
                            "created_at": meta.get("created_at") or None,
                            "is_valid": False,
                            "validation_error": val_err or "Legacy rubric fails schema validation",
                        }
    except Exception as e:
        logger.warning(f"Could not query DB for rubrics list: {e}")

    # Ensure at least the default rubric is present if empty
    if not rubric_map:
        try:
            fixture_path = Path(__file__).parents[4] / "tests" / "fixtures" / "rubrics" / "rubric.json"
            if fixture_path.exists():
                with open(fixture_path, encoding="utf-8") as f:
                    default_rubric = Rubric.model_validate(json.load(f))
                    rubric_map[default_rubric.id] = _serialize_rubric_with_meta(default_rubric)
        except Exception:
            pass

    return list(rubric_map.values())


@router.post("/generate")
async def generate_rubric(
    payload: GenerateRubricInput,
    current_user: dict = Depends(get_current_user),
) -> Dict[str, Any]:
    try:
        draft = await generate_rubric_draft(payload)
        draft["provider"] = "autorubric"
        draft["model"] = "autorubric"
        return draft
    except RubricGenerationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RubricGenerationValidationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("")
async def create_rubric(
    payload: Dict[str, Any] = Body(...),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)
) -> Dict[str, Any]:
    question = ""
    reference_answer = ""
    subject = ""
    criterion_details: Dict[str, Any] = {}
    rubric_id = payload.get("id") or f"r_{uuid.uuid4().hex[:8]}"
    title = str(payload.get("title") or "").strip()
    question = str(payload.get("question") or "").strip()
    reference_answer = str(payload.get("reference_answer") or "").strip()
    subject = str(payload.get("subject") or "").strip()
    raw_criteria = payload.get("criteria", [])
    if not isinstance(raw_criteria, list):
        raise HTTPException(status_code=400, detail="'criteria' must be a list of objects")

    criterion_details = _extract_meta(payload).get("criterion_details", {})
    if "credit_map" in payload and isinstance(payload["credit_map"], dict):
        try:
            credit_map = CreditMap.model_validate(payload["credit_map"])
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid credit_map: {exc}") from exc
    else:
        credit_map = CreditMap()

    if payload.get("max_score") is None:
        total_weight = sum(
            float(c["weight"])
            for c in raw_criteria
            if isinstance(c, dict)
            and not isinstance(c.get("weight"), bool)
            and isinstance(c.get("weight"), (int, float))
        )
        max_score = total_weight
    else:
        raw_max = payload.get("max_score")
        if isinstance(raw_max, bool) or not isinstance(raw_max, (int, float)):
            raise HTTPException(status_code=400, detail="max_score must be a positive number")
        max_score = float(raw_max)

    raw_for_compile = {
        "id": rubric_id,
        "title": title,
        "criteria": raw_criteria,
        "credit_map": credit_map.model_dump(),
        "max_score": max_score,
    }
    try:
        rubric = compile_rubric(raw_for_compile)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    _rubrics[rubric.id] = rubric
    existing_created_at = _rubric_metadata.get(rubric.id, {}).get("created_at")
    created_at = (
        str(payload.get("created_at")).strip()
        if isinstance(payload, dict) and payload.get("created_at")
        else (existing_created_at or datetime.now(timezone.utc).isoformat())
    )
    _rubric_metadata[rubric.id] = {
        "question": question,
        "reference_answer": reference_answer,
        "subject": subject,
        "created_at": created_at,
        "criterion_details": criterion_details,
    }
    stored_data = _serialize_rubric_with_meta(rubric, _rubric_metadata[rubric.id])
    try:
        async with AsyncSessionLocal() as session:
            model = RubricModel(id=rubric.id, title=rubric.title, data=stored_data)
            await session.merge(model)
            await session.commit()
    except Exception as e:
        logger.warning(f"Could not persist rubric {rubric.id} to DB: {e}")

    return stored_data


@router.get("/{rubric_id}")
async def get_rubric(
    rubric_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)
) -> Dict[str, Any]:
    try:
        async with AsyncSessionLocal() as session:
            res = await session.execute(select(RubricModel).where(RubricModel.id == rubric_id))
            row = res.scalar_one_or_none()
            if row and row.data:
                rubric = Rubric.model_validate(row.data)
                meta = _extract_meta(row.data)
                _rubrics[rubric_id] = rubric
                _rubric_metadata[rubric_id] = meta
                valid, val_err = is_valid_rubric_data(row.data)
                return _serialize_rubric_with_meta(
                    rubric, meta, is_valid=valid, validation_error=val_err
                )
    except Exception as e:
        logger.warning(f"Could not query DB for rubric {rubric_id}: {e}")

    if rubric_id in _rubrics:
        return _serialize_rubric_with_meta(_rubrics[rubric_id])

    try:
        fixture_path = Path(__file__).parents[4] / "tests" / "fixtures" / "rubrics" / "rubric.json"
        if fixture_path.exists():
            with open(fixture_path, encoding="utf-8") as f:
                fix_data = json.load(f)
                if fix_data.get("id") == rubric_id:
                    return Rubric.model_validate(fix_data)
    except Exception:
        pass

    raise HTTPException(status_code=404, detail="Rubric not found")


@router.delete("/{rubric_id}")
async def delete_rubric(
    rubric_id: str,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)
):
    found = False
    if rubric_id in _rubrics:
        del _rubrics[rubric_id]
        found = True

    try:
        async with AsyncSessionLocal() as session:
            res = await session.execute(select(RubricModel).where(RubricModel.id == rubric_id))
            row = res.scalar_one_or_none()
            if row:
                await session.delete(row)
                await session.commit()
                found = True
    except Exception as e:
        logger.warning(f"Could not delete rubric {rubric_id} from DB: {e}")

    if not found:
        raise HTTPException(status_code=404, detail="Rubric not found")

    return {"status": "ok", "message": f"Rubric {rubric_id} deleted"}
