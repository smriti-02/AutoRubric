from fastapi import APIRouter, Depends, HTTPException, Response
from ..deps import get_current_user
from autorubric.contracts import ScoreResult, Rubric, Classification, CriticVerdict
from autorubric.scorer import score, SCORER_VERSION
from pydantic import BaseModel

router = APIRouter()

@router.get("/{doc_id}")
async def get_result(doc_id: str, current_user: dict = Depends(get_current_user)):
    from autorubric.core.db import AsyncSessionLocal, Result, RubricModel
    from sqlalchemy import select
    from autorubric.core.config import config
    import os
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Result).where(Result.doc_id == doc_id))
        res = result.scalar_one_or_none()
        if not res:
            raise HTTPException(status_code=404, detail="Result not found")
            
        data = dict(res.data or {})
        pdf_path = os.path.join(config.UPLOADS_DIR, f"{doc_id}_annotated.pdf")
        data["annotated_pdf_available"] = os.path.exists(pdf_path)
        data["needs_review"] = res.needs_review

        # Ensure rubric metadata & audit flags are hydrated even for older DB rows
        bundle = res.audit_bundle or {}
        rubric_data = bundle.get("rubric") or {}
        if not rubric_data:
            r_model = await session.get(RubricModel, res.rubric_id)
            if r_model and r_model.data:
                rubric_data = r_model.data
        crit_defs = {c["id"]: c for c in rubric_data.get("criteria", []) if isinstance(c, dict) and "id" in c}
        verdicts_by_cls = {v["classification_id"]: v for v in bundle.get("verdicts", []) if isinstance(v, dict)}
        cls_by_crit = {}
        for c in bundle.get("classifications", []):
            if isinstance(c, dict) and "criterion_id" in c:
                cls_by_crit.setdefault(c["criterion_id"], []).append(c)

        review_reasons = list(data.get("review_reasons") or [])
        for crit_entry in data.get("per_criterion", []):
            cid = crit_entry.get("criterion_id", "")
            cdef = crit_defs.get(cid, {})
            crit_entry.setdefault("criterion_description", cdef.get("description", cid))
            crit_entry.setdefault("weight", cdef.get("weight", 0.0))
            crit_entry.setdefault("capped", False)
            crit_entry.setdefault("evidence_text", "")
            crit_entry.setdefault("feedback", "")
            if "flags" not in crit_entry:
                flags = []
                for c in cls_by_crit.get(cid, []):
                    v = verdicts_by_cls.get(c.get("id"))
                    if v:
                        for code in v.get("flags", []):
                            flags.append({"code": code, "reason": v.get("reason", "")})
                        if not v.get("trusted", True):
                            review_reasons.append(f"Criterion {cid}: {v.get('reason', 'Untrusted classification')}")
                crit_entry["flags"] = flags

        data["review_reasons"] = list(dict.fromkeys(review_reasons))
        if not data.get("rubric_title") and rubric_data.get("title"):
            data["rubric_title"] = rubric_data["title"]

        # Sanitize teacher-facing payload: never expose internal model names, providers,
        # raw probabilities, remote URLs, or internal verifier disagreements to teachers.
        if "provenance" in data and isinstance(data["provenance"], dict):
            data["provenance"] = {
                "evaluation_status": "Evaluation completed by AutoRubric.",
                "evaluator": {
                    "display_name": "AutoRubric",
                },
            }
        data.pop("verification_records", None)
        data.pop("primary_classifications", None)
        data.pop("secondary_evaluations", None)

        return data

@router.get("/{doc_id}/pdf")
async def get_result_pdf(doc_id: str, current_user: dict = Depends(get_current_user)):
    from fastapi.responses import FileResponse
    from autorubric.core.config import config
    import os
    
    pdf_path = os.path.join(config.UPLOADS_DIR, f"{doc_id}_annotated.pdf")
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="PDF not found")
        
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"{doc_id}_annotated.pdf")

class VerifyResponse(BaseModel):
    match: bool
    differences: list[str]

@router.post("/{doc_id}/verify", response_model=VerifyResponse)
async def verify_result(doc_id: str, current_user: dict = Depends(get_current_user)):
    from autorubric.core.db import AsyncSessionLocal, Result
    from sqlalchemy import select
    # Attempt verification using real stored audit bundle
    try:
        async with AsyncSessionLocal() as session:
            res = (await session.execute(select(Result).where(Result.doc_id == doc_id))).scalar_one_or_none()
            if res and res.audit_bundle:
                bundle = res.audit_bundle
                rubric = Rubric.model_validate(bundle["rubric"])
                classifications = [Classification.model_validate(c) for c in bundle.get("classifications", [])]
                verdicts = [CriticVerdict.model_validate(v) for v in bundle.get("verdicts", [])]
                new_score = score(classifications, rubric, verdicts)
                new_score.doc_id = doc_id
                
                diffs = []
                orig_score = getattr(res, "total_score", None)
                if orig_score is None:
                    orig_score = res.data.get("total", res.data.get("total_score", 0.0))
                new_tot = getattr(new_score, "total", getattr(new_score, "total_score", 0.0))
                if abs(new_tot - float(orig_score)) > 1e-4:
                    diffs.append(f"Score recalculation mismatch: {new_tot} vs {orig_score}")
                return {"match": len(diffs) == 0, "differences": diffs}
    except Exception:
        pass

    raise HTTPException(status_code=404, detail="No audit bundle is available for this result")

@router.get("/{doc_id}/propositions")
async def get_result_propositions(doc_id: str, current_user: dict = Depends(get_current_user)):
    from autorubric.core.db import AsyncSessionLocal, Result
    from sqlalchemy import select
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Result).where(Result.doc_id == doc_id))
        res = result.scalar_one_or_none()
        if not res:
            raise HTTPException(status_code=404, detail="Result not found")
            
        data = res.data
        return {"propositions": data.get("propositions", [])}
