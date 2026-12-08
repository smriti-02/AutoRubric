from fastapi import APIRouter, Depends, File, UploadFile, Form, HTTPException, BackgroundTasks, Query
from typing import Annotated, Any, Dict, List, Optional
import uuid
import os
import fitz  # PyMuPDF
import logging
import threading
from sqlalchemy import select

from ..deps import get_current_user
from .analytics import _resolve_max_total, _resolve_rubric_title
from autorubric.workers.tasks import run_pipeline, execute_pipeline_sync
from autorubric.core.config import config
from autorubric.core.db import AsyncSessionLocal, Submission, Job, Result, RubricModel
from autorubric.contracts import JobStatus

logger = logging.getLogger(__name__)
router = APIRouter()

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_PAGES = 50

def validate_pdf(content: bytes) -> None:
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File too large")
        
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Invalid PDF magic bytes")
        
    try:
        doc = fitz.open(stream=content, filetype="pdf")
    except Exception:
        raise HTTPException(status_code=400, detail="Could not parse PDF")
        
    if doc.is_encrypted:
        doc.close()
        raise HTTPException(status_code=400, detail="PDF is encrypted")
        
    if doc.page_count > MAX_PAGES:
        doc.close()
        raise HTTPException(status_code=400, detail=f"PDF has too many pages (max {MAX_PAGES})")
        
    doc.close()

async def process_upload(
    file: UploadFile,
    rubric_id: str,
    cohort_id: Optional[str] = None,
    background_tasks: Optional[BackgroundTasks] = None
) -> dict:
    content = await file.read()
    validate_pdf(content)
    
    doc_id = f"doc-{uuid.uuid4()}"
    job_id = f"job-{uuid.uuid4()}"
    
    os.makedirs(config.UPLOADS_DIR, exist_ok=True)
    file_path = os.path.join(config.UPLOADS_DIR, f"{doc_id}.pdf")
    with open(file_path, "wb") as f:
        f.write(content)
        
    rubric_dict = None
    try:
        async with AsyncSessionLocal() as session:
            r_model = await session.get(RubricModel, rubric_id)
            if r_model and r_model.data:
                rubric_dict = r_model.data
    except Exception as e:
        logger.warning(f"Error fetching rubric from DB: {e}")

    if not rubric_dict:
        from .rubrics import _rubrics, _rubric_metadata
        if rubric_id in _rubrics:
            rubric_dict = _rubrics[rubric_id].model_dump()
            rubric_dict.update(_rubric_metadata.get(rubric_id, {}))

    if not rubric_dict:
        raise HTTPException(status_code=404, detail=f"Rubric '{rubric_id}' not found")

    # Persist submission and job
    try:
        async with AsyncSessionLocal() as session:
            sub = Submission(id=doc_id, filename=file.filename or "unknown.pdf", rubric_id=rubric_id, cohort_id=cohort_id)
            job = Job(id=job_id, submission_id=doc_id, status=JobStatus.QUEUED)
            session.add(sub)
            session.add(job)
            await session.commit()
    except Exception as e:
        logger.error(f"Failed to persist submission/job in DB: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to initialize submission job")

    # Execute pipeline asynchronously
    def _safe_run():
        try:
            print(f"[PIPELINE] Starting pipeline execution for job: {job_id}")
            res = execute_pipeline_sync(job_id, rubric_dict, content, doc_id=doc_id)
            print(f"[PIPELINE] Successfully finished job {job_id}: {res}")
        except Exception as e:
            import traceback
            print(f"[PIPELINE ERROR] Failed job {job_id}: {e}\n{traceback.format_exc()}")

    if background_tasks is not None:
        background_tasks.add_task(_safe_run)
    else:
        t = threading.Thread(target=_safe_run, daemon=False)
        t.start()
    
    return {"filename": file.filename, "doc_id": doc_id, "job_id": job_id, "status": "QUEUED"}


@router.get("")
async def list_submissions(
    status: Optional[str] = Query(None),
    rubric_id: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    current_user: dict = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    try:
        async with AsyncSessionLocal() as session:
            sub_stmt = select(Submission).order_by(Submission.created_at.desc())
            if rubric_id:
                sub_stmt = sub_stmt.where(Submission.rubric_id == rubric_id)
            submissions = (await session.execute(sub_stmt)).scalars().all()
            jobs = (await session.execute(select(Job))).scalars().all()
            results = (await session.execute(select(Result))).scalars().all()
            rubrics = (await session.execute(select(RubricModel))).scalars().all()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Submission history unavailable: {exc}") from exc

    job_by_sub = {j.submission_id: j for j in jobs}
    result_by_doc = {r.doc_id: r for r in results}
    rubric_by_id = {r.id: r for r in rubrics}

    items: List[Dict[str, Any]] = []
    for sub in submissions:
        job = job_by_sub.get(sub.id)
        res = result_by_doc.get(sub.id)
        status_val = (
            (job.status.value if hasattr(job.status, "value") else str(job.status))
            if job
            else ("DONE" if res else "UNKNOWN")
        )
        if status and status_val.upper() != status.strip().upper():
            continue

        max_marks = _resolve_max_total(res, rubric_by_id) if res else None
        if max_marks is not None:
            max_marks = round(max_marks, 2)
        total_marks = round(float(res.total_score), 2) if res else None
        pct = round((float(res.total_score) / max_marks) * 100.0, 1) if (res and max_marks and max_marks > 0) else None

        items.append({
            "doc_id": sub.id,
            "job_id": job.id if job else None,
            "filename": sub.filename,
            "rubric_id": sub.rubric_id,
            "rubric_title": _resolve_rubric_title(sub.rubric_id, res, rubric_by_id),
            "cohort_id": sub.cohort_id,
            "status": status_val,
            "error": job.error if job else None,
            "total_marks": total_marks,
            "max_marks": max_marks,
            "percentage": pct,
            "needs_review": bool(res.needs_review) if res else status_val == "NEEDS_REVIEW",
            "created_at": sub.created_at.isoformat() if sub.created_at else None,
        })
        if len(items) >= limit:
            break

    return items


@router.post("")
async def create_submission(
    rubric_id: Annotated[str, Form()],
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None,
    current_user: dict = Depends(get_current_user)
):
    result = await process_upload(file, rubric_id, background_tasks=background_tasks)
    return {"job_id": result["job_id"], "doc_id": result["doc_id"], "filename": result["filename"], "status": result.get("status", "QUEUED")}


@router.post("/batch")
async def create_batch_submission(
    rubric_id: Annotated[str, Form()],
    files: list[UploadFile] = File(...),
    cohort_id: Optional[str] = Form(None),
    cohort_name: Optional[str] = Form(None),
    background_tasks: BackgroundTasks = None,
    current_user: dict = Depends(get_current_user)
):
    chosen_cohort = cohort_id or cohort_name
    actual_cohort_id = chosen_cohort.strip() if chosen_cohort and chosen_cohort.strip() else f"cohort-{uuid.uuid4().hex[:8]}"
    results = []
    errors = []
    
    for file in files:
        try:
            res = await process_upload(file, rubric_id, actual_cohort_id, background_tasks=background_tasks)
            results.append(res)
        except HTTPException as e:
            errors.append({"filename": file.filename, "error": e.detail})
            
    return {
        "cohort_id": actual_cohort_id,
        "results": results,
        "errors": errors,
        "jobs": [{"job_id": r["job_id"], "file_name": r["filename"], "doc_id": r["doc_id"]} for r in results]
    }
