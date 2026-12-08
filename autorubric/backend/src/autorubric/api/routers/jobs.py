from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from ..deps import get_current_user
from autorubric.contracts import JobStatus
from autorubric.core.config import config
from autorubric.core.db import AsyncSessionLocal, Job, JobEvent, Submission, RubricModel
from autorubric.workers.tasks import execute_pipeline_sync
from sqlalchemy import select
from datetime import datetime
import logging
import os

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/{job_id}")
async def get_job_status(job_id: str, current_user: dict = Depends(get_current_user)):
    try:
        async with AsyncSessionLocal() as session:
            job = await session.get(Job, job_id)
            if job:
                events_res = await session.execute(
                    select(JobEvent).where(JobEvent.job_id == job_id).order_by(JobEvent.started_at)
                )
                events = [
                    {
                        "stage": e.stage,
                        "started_at": e.started_at.isoformat() if e.started_at else None,
                        "finished_at": e.finished_at.isoformat() if e.finished_at else None,
                        "ok": e.ok,
                        "error": e.error,
                    }
                    for e in events_res.scalars().all()
                ]
                status_val = job.status.value if hasattr(job.status, "value") else str(job.status)
                return {
                    "job_id": job.id,
                    "submission_id": job.submission_id,
                    "doc_id": job.submission_id,
                    "status": status_val,
                    "error": job.error,
                    "created_at": job.created_at.isoformat() if job.created_at else datetime.utcnow().isoformat(),
                    "updated_at": job.updated_at.isoformat() if job.updated_at else datetime.utcnow().isoformat(),
                    "events": events,
                }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Job storage is unavailable: {exc}") from exc

    raise HTTPException(status_code=404, detail="Job not found")

@router.post("/{job_id}/retry")
async def retry_job(
    job_id: str,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
):
    async with AsyncSessionLocal() as session:
        job = await session.get(Job, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        sub = await session.get(Submission, job.submission_id)
        if not sub:
            raise HTTPException(status_code=404, detail="Submission record not found")

        r_model = await session.get(RubricModel, sub.rubric_id)
        if not r_model or not r_model.data:
            raise HTTPException(status_code=404, detail=f"Rubric '{sub.rubric_id}' not found")

        pdf_path = os.path.join(config.UPLOADS_DIR, f"{sub.id}.pdf")
        if not os.path.exists(pdf_path):
            raise HTTPException(status_code=404, detail="Uploaded PDF file not found on disk")

        with open(pdf_path, "rb") as f:
            pdf_bytes = f.read()

        rubric_dict = r_model.data
        doc_id = sub.id
        job.status = JobStatus.QUEUED
        job.error = None
        await session.commit()

    def _safe_retry():
        try:
            execute_pipeline_sync(job_id, rubric_dict, pdf_bytes, doc_id=doc_id)
        except Exception as exc:
            logger.error(f"Retry execution failed for job {job_id}: {exc}", exc_info=True)

    background_tasks.add_task(_safe_retry)
    return {"message": "Job requeued", "job_id": job_id, "status": "QUEUED"}
