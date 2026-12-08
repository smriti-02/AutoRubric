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

from autorubric.contracts import Rubric
from autorubric.contracts.rubric import Criterion, CreditMap
from autorubric.core.config import config
from autorubric.core.db import AsyncSessionLocal, RubricModel
from autorubric.core.security import decode_access_token
from autorubric.nlp.compiler import compile_rubric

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


def _serialize_rubric_with_meta(rubric: Rubric, meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    out = rubric.model_dump()
    m = meta or _rubric_metadata.get(rubric.id, {})
    if m.get("question"):
        out["question"] = m["question"]
    if m.get("reference_answer"):
        out["reference_answer"] = m["reference_answer"]
    if m.get("created_at"):
        out["created_at"] = m["created_at"]
    return out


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
                if r.data:
                    validated = Rubric.model_validate(r.data)
                    meta = {
                        "question": r.data.get("question", ""),
                        "reference_answer": r.data.get("reference_answer", ""),
                        "created_at": r.data.get("created_at", ""),
                    }
                    rubric_map[r.id] = _serialize_rubric_with_meta(validated, meta)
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


@router.post("")
async def create_rubric(
    payload: Union[Rubric, Dict[str, Any]] = Body(...),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)
) -> Dict[str, Any]:
    question = ""
    reference_answer = ""
    if isinstance(payload, dict):
        rubric_id = payload.get("id") or f"r_{uuid.uuid4().hex[:8]}"
        title = payload.get("title", "Untitled Rubric")
        question = str(payload.get("question") or "").strip()
        reference_answer = str(payload.get("reference_answer") or "").strip()
        raw_criteria = payload.get("criteria", [])
        criteria = [Criterion.model_validate(c) for c in raw_criteria]

        if "credit_map" in payload and isinstance(payload["credit_map"], dict):
            credit_map = CreditMap.model_validate(payload["credit_map"])
        else:
            credit_map = CreditMap()

        total_weight = sum(c.weight for c in criteria)
        max_score = float(payload.get("max_score") or total_weight)
        if abs(total_weight - max_score) > 1e-4:
            max_score = total_weight

        raw_for_compile = {
            "id": rubric_id,
            "title": title,
            "criteria": [c.model_dump() for c in criteria],
            "credit_map": credit_map.model_dump(),
            "max_score": max_score,
        }
        try:
            rubric = compile_rubric(raw_for_compile)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    else:
        rubric = payload
        try:
            compile_rubric(rubric.model_dump())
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
        "created_at": created_at,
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
                meta = {
                    "question": row.data.get("question", ""),
                    "reference_answer": row.data.get("reference_answer", ""),
                    "created_at": row.data.get("created_at", ""),
                }
                _rubrics[rubric_id] = rubric
                _rubric_metadata[rubric_id] = meta
                return _serialize_rubric_with_meta(rubric, meta)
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
