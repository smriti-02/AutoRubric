from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from ..deps import get_current_user
from autorubric.core.db import AsyncSessionLocal, Job, Result, RubricModel, Submission
from autorubric.nlp.compiler import compile_rubric

router = APIRouter()


def _resolve_max_total(res: Result, rubric_by_id: Dict[str, RubricModel]) -> Optional[float]:
    data = res.data or {}
    raw_max = data.get("max_total")
    if isinstance(raw_max, (int, float)) and raw_max > 0:
        return float(raw_max)
    r_model = rubric_by_id.get(res.rubric_id)
    if r_model and isinstance(r_model.data, dict):
        rm_max = r_model.data.get("max_score")
        if isinstance(rm_max, (int, float)) and rm_max > 0:
            return float(rm_max)
    return None


def _resolve_rubric_title(
    rubric_id: str,
    res: Optional[Result],
    rubric_by_id: Dict[str, RubricModel],
) -> str:
    if res and isinstance(res.data, dict):
        rt = res.data.get("rubric_title")
        if isinstance(rt, str) and rt.strip():
            return rt.strip()
    r_model = rubric_by_id.get(rubric_id)
    if r_model and r_model.title:
        return r_model.title
    return rubric_id


def _rubric_summary_entry(r_model: RubricModel) -> Dict[str, Any]:
    data = r_model.data if isinstance(r_model.data, dict) else {}
    criteria = data.get("criteria") if isinstance(data.get("criteria"), list) else []
    max_score = data.get("max_score")
    if not isinstance(max_score, (int, float)):
        max_score = sum(
            float(c.get("weight", 0.0))
            for c in criteria
            if isinstance(c, dict) and isinstance(c.get("weight"), (int, float))
        )
    created_at = data.get("created_at") if isinstance(data.get("created_at"), str) else None
    is_valid = False
    try:
        compile_rubric(data)
        is_valid = True
    except ValueError:
        is_valid = False

    return {
        "id": r_model.id,
        "title": r_model.title,
        "criteria_count": len(criteria),
        "max_score": round(float(max_score), 2),
        "created_at": created_at,
        "is_valid": is_valid,
    }


@router.get("/summary")
async def get_analytics_summary(
    current_user: dict = Depends(get_current_user),
) -> Dict[str, Any]:
    try:
        async with AsyncSessionLocal() as session:
            rubrics = (await session.execute(select(RubricModel))).scalars().all()
            submissions = (
                await session.execute(select(Submission).order_by(Submission.created_at.desc()))
            ).scalars().all()
            jobs = (await session.execute(select(Job))).scalars().all()
            results = (await session.execute(select(Result))).scalars().all()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Analytics storage unavailable: {exc}") from exc

    rubric_by_id = {r.id: r for r in rubrics}
    job_by_sub = {j.submission_id: j for j in jobs}
    result_by_doc = {r.doc_id: r for r in results}

    grade_distribution: Dict[str, int] = {
        "FULL_CREDIT": 0,
        "PARTIAL_CREDIT": 0,
        "MISCONCEPTION": 0,
        "NO_CREDIT": 0,
    }

    total_awarded_marks = 0.0
    total_max_marks = 0.0
    evaluated_with_max = 0
    needs_review_docs = set()

    for res in results:
        max_total = _resolve_max_total(res, rubric_by_id)
        if max_total and max_total > 0:
            total_awarded_marks += float(res.total_score)
            total_max_marks += max_total
            evaluated_with_max += 1
        if res.needs_review:
            needs_review_docs.add(res.doc_id)

        data = res.data if isinstance(res.data, dict) else {}
        for entry in data.get("per_criterion", []) or []:
            if not isinstance(entry, dict):
                continue
            label = entry.get("label")
            if label in grade_distribution:
                grade_distribution[label] += 1

    for job in jobs:
        status_val = job.status.value if hasattr(job.status, "value") else str(job.status)
        if status_val == "NEEDS_REVIEW":
            needs_review_docs.add(job.submission_id)

    daily_buckets: Dict[str, Dict[str, float]] = defaultdict(
        lambda: {"count": 0, "awarded": 0.0, "max_marks": 0.0}
    )
    trend_points: List[Dict[str, Any]] = []
    recent_evaluations: List[Dict[str, Any]] = []
    per_rubric_stats: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"evaluation_count": 0, "awarded": 0.0, "max_marks": 0.0, "needs_review_count": 0}
    )

    for sub in submissions:
        job = job_by_sub.get(sub.id)
        res = result_by_doc.get(sub.id)
        status_val = (
            (job.status.value if hasattr(job.status, "value") else str(job.status))
            if job
            else ("DONE" if res else "UNKNOWN")
        )
        rubric_title = _resolve_rubric_title(sub.rubric_id, res, rubric_by_id)
        created_iso = sub.created_at.isoformat() if isinstance(sub.created_at, datetime) else None

        total_marks: Optional[float] = round(float(res.total_score), 2) if res else None
        max_marks: Optional[float] = _resolve_max_total(res, rubric_by_id) if res else None
        if max_marks is not None:
            max_marks = round(max_marks, 2)
        pct: Optional[float] = (
            round((float(res.total_score) / max_marks) * 100.0, 1)
            if (res and max_marks and max_marks > 0)
            else None
        )

        if res:
            if sub.created_at:
                day_key = sub.created_at.strftime("%Y-%m-%d")
                daily_buckets[day_key]["count"] += 1
                if max_marks and max_marks > 0:
                    daily_buckets[day_key]["awarded"] += float(res.total_score)
                    daily_buckets[day_key]["max_marks"] += max_marks

            trend_points.append({
                "doc_id": sub.id,
                "filename": sub.filename,
                "rubric_title": rubric_title,
                "date": created_iso,
                "score": total_marks,
                "max_score": max_marks,
                "percentage": pct,
            })

            r_stat = per_rubric_stats[sub.rubric_id]
            r_stat["evaluation_count"] += 1
            if max_marks and max_marks > 0:
                r_stat["awarded"] += float(res.total_score)
                r_stat["max_marks"] += max_marks
            if res.needs_review or status_val == "NEEDS_REVIEW":
                r_stat["needs_review_count"] += 1

        if len(recent_evaluations) < 10:
            recent_evaluations.append({
                "doc_id": sub.id,
                "job_id": job.id if job else None,
                "filename": sub.filename,
                "rubric_id": sub.rubric_id,
                "rubric_title": rubric_title,
                "total_marks": total_marks,
                "max_marks": max_marks,
                "percentage": pct,
                "needs_review": bool(res.needs_review) if res else status_val == "NEEDS_REVIEW",
                "status": status_val,
                "created_at": created_iso,
            })

    evaluations_over_time = []
    for day_key in sorted(daily_buckets.keys()):
        bucket = daily_buckets[day_key]
        day_avg = (
            round((bucket["awarded"] / bucket["max_marks"]) * 100.0, 1)
            if bucket["max_marks"] > 0
            else None
        )
        evaluations_over_time.append({
            "date": day_key,
            "count": int(bucket["count"]),
            "average_score": day_avg,
        })

    # Reverse trend points into chronological order (up to latest 15)
    average_score_trend = list(reversed(trend_points[:15]))

    all_rubric_summaries = [_rubric_summary_entry(r) for r in rubrics]
    valid_rubric_summaries = [item for item in all_rubric_summaries if item["is_valid"]]
    valid_rubric_summaries.sort(key=lambda item: item["created_at"] or "", reverse=True)

    rubric_breakdown = []
    for item in valid_rubric_summaries:
        stat = per_rubric_stats.get(item["id"])
        eval_count = stat["evaluation_count"] if stat else 0
        avg_pct = (
            round((stat["awarded"] / stat["max_marks"]) * 100.0, 1)
            if (stat and stat["max_marks"] > 0)
            else None
        )
        rubric_breakdown.append({
            "rubric_id": item["id"],
            "rubric_title": item["title"],
            "criteria_count": item["criteria_count"],
            "max_score": item["max_score"],
            "evaluation_count": eval_count,
            "average_score": avg_pct,
            "needs_review_count": stat["needs_review_count"] if stat else 0,
        })

    overall_avg_pct = (
        round((total_awarded_marks / total_max_marks) * 100.0, 1)
        if total_max_marks > 0
        else None
    )

    return {
        "total_evaluated": len(results),
        "total_submissions": len(submissions),
        "average_score": overall_avg_pct,
        "average_marks": round(total_awarded_marks / evaluated_with_max, 2) if evaluated_with_max > 0 else None,
        "average_max_marks": round(total_max_marks / evaluated_with_max, 2) if evaluated_with_max > 0 else None,
        "total_awarded_marks": round(total_awarded_marks, 2),
        "total_max_marks": round(total_max_marks, 2),
        "total_rubrics": len(valid_rubric_summaries),
        "invalid_rubrics_count": len(all_rubric_summaries) - len(valid_rubric_summaries),
        "needs_review": len(needs_review_docs),
        "total_classifications": sum(grade_distribution.values()),
        "grade_distribution": grade_distribution,
        "evaluations_over_time": evaluations_over_time,
        "average_score_trend": average_score_trend,
        "recent_evaluations": recent_evaluations,
        "recent_rubrics": valid_rubric_summaries[:5],
        "rubric_breakdown": rubric_breakdown,
    }
