from .state import PipelineState
from autorubric.contracts import JobStatus
from autorubric.extraction import extract
from autorubric.nlp import segment
from autorubric.retrieval import match, embed_propositions
from autorubric.evaluator import classify
from autorubric.audit import audit
from autorubric.scorer import score, SCORER_VERSION
from autorubric.annotation import annotate
from autorubric.core.config import config
import os
import datetime
import json
import asyncio
import concurrent.futures
from functools import wraps


import threading

_thread_local = threading.local()

def _get_thread_loop():
    if not hasattr(_thread_local, "loop") or _thread_local.loop is None or _thread_local.loop.is_closed():
        _thread_local.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_thread_local.loop)
    return _thread_local.loop

def _run_sync(coro):
    """Run an async coroutine from sync code safely handling active event loops."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()
    else:
        return _get_thread_loop().run_until_complete(coro)


def track_stage(stage_name: str, new_status: JobStatus):
    def decorator(func):
        @wraps(func)
        def wrapper(state: dict) -> dict:
            job_id = state.get("job_id") or state.get("doc_id", "unknown")
            now_utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
            started_at = now_utc
            state["status"] = new_status
            
            from autorubric.core.db import AsyncSessionLocal, Job, JobEvent
            
            async def log_start():
                try:
                    async with AsyncSessionLocal() as session:
                        import uuid
                        job = await session.get(Job, job_id)
                        if job:
                            job.status = new_status
                            job.updated_at = now_utc
                        event = JobEvent(id=str(uuid.uuid4()), job_id=job_id, stage=stage_name, started_at=started_at)
                        session.add(event)
                        await session.commit()
                except Exception as ex:
                    import logging
                    logging.getLogger(__name__).warning(f"Error logging stage start {stage_name}: {ex}")
            
            try:
                _run_sync(log_start())
            except Exception:
                pass
            
            try:
                new_state = func(state)
                
                async def log_success():
                    try:
                        async with AsyncSessionLocal() as session:
                            from sqlalchemy import select
                            stmt = select(JobEvent).where(JobEvent.job_id == job_id, JobEvent.stage == stage_name).order_by(JobEvent.started_at.desc())
                            event = (await session.execute(stmt)).scalars().first()
                            if event:
                                event.finished_at = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
                                event.ok = True
                            await session.commit()
                    except Exception as ex:
                        import logging
                        logging.getLogger(__name__).warning(f"Error logging stage success {stage_name}: {ex}")
                
                try:
                    _run_sync(log_success())
                except Exception:
                    pass
                
                return new_state
            except Exception as e:
                async def log_failure():
                    try:
                        async with AsyncSessionLocal() as session:
                            from sqlalchemy import select
                            stmt = select(JobEvent).where(JobEvent.job_id == job_id, JobEvent.stage == stage_name).order_by(JobEvent.started_at.desc())
                            event = (await session.execute(stmt)).scalars().first()
                            if event:
                                event.finished_at = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
                                event.ok = False
                                event.error = str(e)
                            await session.commit()
                    except Exception as ex:
                        import logging
                        logging.getLogger(__name__).warning(f"Error logging stage failure {stage_name}: {ex}")
                        
                try:
                    _run_sync(log_failure())
                except Exception:
                    pass
                raise
        return wrapper
    return decorator


@track_stage("extract", JobStatus.EXTRACTING)
def node_extract(state: PipelineState):
    from autorubric.extraction import extract
    from autorubric.core.errors import PermanentError

    tokens = extract(state["pdf_bytes"])
    if not tokens or not any(t.text and t.text.strip() for t in tokens):
        raise PermanentError(
            "No readable text could be extracted from this PDF. "
            "Please upload a PDF containing selectable digital text."
        )
    state["tokens"] = tokens
    return state


@track_stage("segment", JobStatus.SEGMENTING)
def node_segment(state: PipelineState):
    from autorubric.nlp import segment
    propositions = segment(state["tokens"], doc_id=state.get("doc_id", ""))
    
    # Set from_hidden_text on propositions
    token_dict = {t.id: t for t in state["tokens"]}
    for prop in propositions:
        if not prop.from_hidden_text:
            if any(token_dict.get(tid) and token_dict[tid].is_hidden for tid in prop.token_ids):
                prop.from_hidden_text = True
                
    state["propositions"] = propositions
    
    # Store embed_propositions output in job_artifacts
    from autorubric.retrieval import embed_propositions
    embeddings = embed_propositions(propositions)
        
    from autorubric.core.db import AsyncSessionLocal, JobArtifact
    
    async def save_artifact():
        try:
            async with AsyncSessionLocal() as session:
                job_id = state.get("job_id") or state.get("doc_id", "unknown")
                art = JobArtifact(
                    id=f"art-{job_id}-embed",
                    job_id=job_id,
                    stage="segment",
                    payload={"embeddings": embeddings}
                )
                session.add(art)
                await session.commit()
        except Exception:
            pass
            
    try:
        _run_sync(save_artifact())
    except Exception:
        pass
    
    return state


@track_stage("retrieve", JobStatus.RETRIEVING)
def node_retrieve(state: PipelineState):
    from autorubric.retrieval import match
    state["candidates"] = match(state["propositions"], state["rubric"])
    return state


# EvalPairs helper
class EvalPairAdapter:
    def __init__(self, prop_id, criterion_id, proposition_text, criterion_text, similarity):
        self.prop_id = prop_id
        self.criterion_id = criterion_id
        self.proposition_text = proposition_text
        self.criterion_text = criterion_text
        self.similarity = similarity
        
    def __getattr__(self, name):
        if name in ["prop_id", "criterion_id", "similarity"]:
            return self.__dict__[name]
        raise AttributeError(name)


@track_stage("evaluate", JobStatus.EVALUATING)
def node_evaluate(state: PipelineState):
    from autorubric.evaluator import classify_with_provenance, model_info
    from autorubric.evaluator.classifier import get_evaluator_backend
    from autorubric.contracts import Classification, EvalPair, Proposition, BBox
    import re

    backend = get_evaluator_backend()
    rubric_meta = state.get("rubric_metadata") or {}
    question_text = (rubric_meta.get("question") or "").strip()
    reference_answer = (rubric_meta.get("reference_answer") or "").strip()

    # If Groq backend is explicitly configured, evaluate visible text only (never raw hidden tokens)
    if backend == "groq":
        from autorubric.evaluator.groq_evaluator import evaluate_submission_with_groq

        visible_tokens = [t.text for t in state.get("tokens", []) if not t.is_hidden]
        visible_text = " ".join(visible_tokens).strip()
        if not visible_text:
            raise ValueError("No visible student answer text found for evaluation.")

        prompt_prefix_parts = []
        if question_text:
            prompt_prefix_parts.append(f"Question: {question_text}")
        if reference_answer:
            prompt_prefix_parts.append(f"Reference Answer: {reference_answer}")
        eval_text = ("\n".join(prompt_prefix_parts) + "\n\nStudent Answer:\n" + visible_text) if prompt_prefix_parts else visible_text

        groq_evals = _run_sync(evaluate_submission_with_groq(eval_text, state["rubric"]))
        classifications = []
        evidence_quotes: dict[str, str] = {}
        criterion_feedback: dict[str, str] = {}
        prop_dict = {p.id: p for p in state.get("propositions", [])}
        used_heuristic_fallback = False

        if "propositions" not in state or state["propositions"] is None:
            state["propositions"] = []

        for i, ev in enumerate(groq_evals):
            cid = ev["criterion_id"]
            quote = (ev.get("evidence_quote") or "").strip()
            reasoning = (ev.get("reasoning") or "").strip()
            if quote:
                evidence_quotes[cid] = quote
            if reasoning:
                criterion_feedback[cid] = reasoning
                if reasoning.startswith("Heuristic overlap score:"):
                    used_heuristic_fallback = True

            matched_prop = None
            best_overlap = 0
            q_words = set(re.findall(r"\w+", quote.lower())) if quote else set()

            for p in state.get("propositions", []):
                if p.from_hidden_text:
                    continue
                p_lower = p.text.lower()
                if quote and (quote.lower() in p_lower or p_lower in quote.lower()):
                    matched_prop = p
                    break
                if q_words:
                    p_words = set(re.findall(r"\w+", p_lower))
                    overlap = len(q_words.intersection(p_words))
                    if overlap > best_overlap:
                        best_overlap = overlap
                        matched_prop = p

            if not matched_prop and state.get("candidates"):
                for cand in state["candidates"]:
                    if cand.criterion_id == cid and cand.prop_id in prop_dict:
                        matched_prop = prop_dict[cand.prop_id]
                        break

            if not matched_prop:
                visible_props = [p for p in state.get("propositions", []) if not p.from_hidden_text]
                if visible_props:
                    matched_prop = visible_props[min(i, len(visible_props) - 1)]

            if not matched_prop:
                matched_prop = Proposition(
                    id=f"p_{cid}_{i}",
                    doc_id=state.get("doc_id", "unknown"),
                    text=quote or f"Assessment evidence for {cid}",
                    token_ids=[],
                    page=1,
                    bboxes=[BBox(x=50.0, y=72.0 + i * 30.0, w=400.0, h=18.0, page=1)]
                )
                state["propositions"].append(matched_prop)
                prop_dict[matched_prop.id] = matched_prop

            classifications.append(Classification(
                id=f"cls_{cid}_{i}",
                prop_id=matched_prop.id,
                criterion_id=cid,
                label=ev["label"],
                confidence=ev["confidence"]
            ))

        info = model_info()
        state["classifications"] = classifications
        state["groq_evidence_quotes"] = evidence_quotes
        state["criterion_feedback"] = criterion_feedback
        state["evaluator_provenance"] = {
            **info,
            "actual_evaluator": "heuristic_mock" if used_heuristic_fallback else "groq_llm",
            "fallback_used": used_heuristic_fallback,
        }
        return state

    # Standard / ML transformer or explicit test mock evaluator flow
    props = state.get("propositions", [])
    prop_dict = {p.id: p for p in props}
    crit_dict = {c.id: c for c in state["rubric"].criteria}
    candidates = state.get("candidates", [])

    # Filter out weak visible spillover edges (< 0.50) when a criterion already has
    # stronger visible candidates (>= 0.50), while always preserving hidden-text
    # candidates so the security critic can inspect and flag them.
    crit_has_strong_visible = set()
    for cand in candidates:
        prop_obj = prop_dict.get(cand.prop_id)
        if cand.similarity >= 0.50 and prop_obj and not prop_obj.from_hidden_text:
            crit_has_strong_visible.add(cand.criterion_id)

    # Preserve retrieved candidate pairs; also ensure each criterion has an anchor pair if visible answer exists
    eval_pairs = []
    seen_crit_ids = set()
    for cand in candidates:
        prop_obj = prop_dict.get(cand.prop_id)
        if (
            cand.criterion_id in crit_has_strong_visible
            and cand.similarity < 0.50
            and prop_obj
            and not prop_obj.from_hidden_text
        ):
            continue
        p_text = prop_obj.text if prop_obj else ""
        c_text = crit_dict[cand.criterion_id].description if cand.criterion_id in crit_dict else ""
        seen_crit_ids.add(cand.criterion_id)
        eval_pairs.append(EvalPair(
            prop_id=cand.prop_id,
            criterion_id=cand.criterion_id,
            proposition_text=p_text,
            criterion_text=c_text,
            question_text=question_text,
            reference_answer=reference_answer,
            similarity=cand.similarity
        ))

    visible_props = [p for p in props if not p.from_hidden_text and p.text.strip()]
    if visible_props:
        full_visible_passage = " ".join(p.text.strip() for p in visible_props)
        anchor_prop = visible_props[0]
        for crit in state["rubric"].criteria:
            if crit.id not in seen_crit_ids:
                eval_pairs.append(EvalPair(
                    prop_id=anchor_prop.id,
                    criterion_id=crit.id,
                    proposition_text=full_visible_passage if backend in ("cpu", "gpu", "remote") else anchor_prop.text,
                    criterion_text=crit.description,
                    question_text=question_text,
                    reference_answer=reference_answer,
                    similarity=0.0,
                ))

    if os.environ.get("USE_CELERY_GPU_QUEUE", "false").lower() == "true":
        from autorubric.workers.tasks import evaluate_task
        from celery.result import allow_join_result

        eval_pairs_dict = [ep.model_dump() for ep in eval_pairs]
        with allow_join_result():
            result_json = evaluate_task.delay(eval_pairs_dict).get(timeout=30)
            classifications = [Classification.model_validate(c) for c in result_json]
        provenance = {**model_info(), "actual_evaluator": f"celery_{backend}", "fallback_used": False}
    else:
        classifications, provenance = classify_with_provenance(eval_pairs)

    state["primary_classifications"] = list(classifications)

    if backend in ("remote", "cpu", "gpu"):
        from autorubric.evaluator.verifier import is_groq_verification_enabled, verify_grading_with_secondary_ai

        if is_groq_verification_enabled():
            ver_result = _run_sync(
                verify_grading_with_secondary_ai(
                    rubric=state["rubric"],
                    question=question_text,
                    reference_answer=reference_answer,
                    propositions=props,
                    tokens=state.get("tokens", []),
                    primary_classifications=classifications,
                    primary_probabilities=provenance.get("probabilities"),
                    candidates=candidates,
                )
            )
            classifications = ver_result["classifications"]
            state["verification_records"] = ver_result.get("records") or {}
            state["verification_status"] = ver_result.get("status", "unknown")
            if ver_result.get("criterion_feedback"):
                existing_fb = dict(state.get("criterion_feedback") or {})
                existing_fb.update(ver_result["criterion_feedback"])
                state["criterion_feedback"] = existing_fb
        else:
            state["verification_status"] = "disabled"

    state["classifications"] = classifications
    state["evaluator_provenance"] = provenance
    return state


@track_stage("audit", JobStatus.AUDITING)
def node_audit(state: PipelineState):
    from autorubric.audit import audit
    state["verdicts"] = audit(
        state.get("classifications", []),
        state.get("tokens", []),
        state.get("propositions", []),
        candidates=state.get("candidates", []),
    )
    return state


@track_stage("score", JobStatus.SCORING)
def node_score(state: PipelineState):
    from autorubric.contracts import Label, BBox

    classifications = state.get("classifications", [])
    verdicts = state.get("verdicts", [])
    propositions = state.get("propositions", [])
    rubric = state["rubric"]

    state["audit_bundle"] = {
        "rubric": rubric.model_dump(),
        "primary_classifications": [
            c.model_dump() for c in (state.get("primary_classifications") or classifications)
        ],
        "classifications": [c.model_dump() for c in classifications],
        "verdicts": [v.model_dump() for v in verdicts],
        "verification_status": state.get("verification_status"),
        "verification_records": state.get("verification_records") or {},
        "scorer_version": SCORER_VERSION,
    }

    score_res = score(classifications, rubric, verdicts, propositions=propositions)
    score_res.doc_id = state.get("doc_id", "unknown")

    # Locate evidence bounding boxes directly on the PDF for visual annotation
    rubric_meta = state.get("rubric_metadata") or {}
    groq_quotes = state.get("groq_evidence_quotes") or {}
    criterion_feedback = state.get("criterion_feedback") or {}
    prop_by_id = {p.id: p for p in propositions}
    crit_by_id = {c.id: c for c in rubric.criteria}
    verdict_by_cls = {v.classification_id: v for v in verdicts}

    # Determine best classification per criterion for evidence/confidence/feedback attachment
    # Prefer higher awarded credit first, then higher retrieval similarity to the criterion,
    # then higher model confidence (preventing unrelated low-similarity NO_CREDIT pairs from
    # displacing the most relevant retrieved evidence).
    sim_by_pair = {
        (cand.prop_id, cand.criterion_id): float(cand.similarity)
        for cand in (state.get("candidates") or [])
    }
    best_cls_by_crit = {}
    for c in classifications:
        credit_val = float(getattr(rubric.credit_map, c.label.name))
        c_sim = sim_by_pair.get((c.prop_id, c.criterion_id), 0.0)
        prev = best_cls_by_crit.get(c.criterion_id)
        if prev is None:
            best_cls_by_crit[c.criterion_id] = c
        else:
            prev_credit = float(getattr(rubric.credit_map, prev.label.name))
            prev_sim = sim_by_pair.get((prev.prop_id, prev.criterion_id), 0.0)
            if (credit_val, c_sim, c.confidence) > (prev_credit, prev_sim, prev.confidence):
                best_cls_by_crit[c.criterion_id] = c

    if state.get("pdf_bytes"):
        import fitz
        try:
            doc = fitz.open(stream=state["pdf_bytes"], filetype="pdf")
            for crit in score_res.per_criterion:
                best_c = best_cls_by_crit.get(crit.criterion_id)
                matched_p = prop_by_id.get(best_c.prop_id) if best_c else None
                if matched_p and matched_p.bboxes and crit.trusted:
                    crit.evidence_bboxes = [
                        BBox(x=round(b.x, 2), y=round(b.y, 2), w=round(b.w, 2), h=round(b.h, 2), page=b.page)
                        for b in matched_p.bboxes
                    ]

                quote = groq_quotes.get(crit.criterion_id, "").strip()
                if quote and not crit.evidence_bboxes and crit.trusted:
                    search_candidates = [quote[:60]]
                    words = quote.split()
                    if len(words) >= 3:
                        search_candidates.append(" ".join(words[:4]))
                    found_boxes = []
                    for s in search_candidates:
                        for page_idx in range(doc.page_count):
                            page = doc[page_idx]
                            rects = page.search_for(s)
                            for r in rects:
                                found_boxes.append(BBox(
                                    x=round(r.x0, 2),
                                    y=round(r.y0, 2),
                                    w=round(r.x1 - r.x0, 2),
                                    h=round(r.y1 - r.y0, 2),
                                    page=page_idx + 1
                                ))
                        if found_boxes:
                            break
                    if found_boxes:
                        crit.evidence_bboxes = found_boxes
        except Exception:
            pass

    # Build enriched payload for DB & UI without breaking ScoreResult contract schema
    score_data = score_res.model_dump()
    review_reasons: list[str] = []
    crit_res_map = {cr.criterion_id: cr for cr in score_res.per_criterion}

    for crit_entry in score_data.get("per_criterion", []):
        cid = crit_entry["criterion_id"]
        crit_def = crit_by_id.get(cid)
        best_c = best_cls_by_crit.get(cid)
        matched_p = prop_by_id.get(best_c.prop_id) if best_c else None
        crit_cls = [c for c in classifications if c.criterion_id == cid]

        flags_list = []
        seen_flag_codes = set()
        for c in crit_cls:
            v = verdict_by_cls.get(c.id)
            if v:
                for code in v.flags:
                    if code not in seen_flag_codes:
                        seen_flag_codes.add(code)
                        flags_list.append({"code": code, "reason": v.reason})
                if not v.trusted:
                    review_reasons.append(f"Criterion {cid}: {v.reason or 'Untrusted classification'}")

        expected_un_capped = (
            float(getattr(rubric.credit_map, best_c.label.name))
            if best_c is not None and crit_entry["trusted"]
            else crit_entry["credit"]
        )
        is_capped = bool(
            crit_entry["trusted"]
            and best_c is not None
            and crit_entry["credit"] < expected_un_capped - 1e-6
        )

        ev_text = (groq_quotes.get(cid) or (matched_p.text if matched_p else "") or "").strip()
        lbl = crit_entry["label"]
        desc = crit_def.description if crit_def else cid
        raw_sec_fb = criterion_feedback.get(cid, "").strip()
        if not crit_entry["trusted"]:
            fb_text = "Flagged for manual review by security audit; marks withheld pending verification."
        elif is_capped:
            fb_text = (
                f"Matched evidence \"{ev_text[:180]}\", but marks were capped at PARTIAL_CREDIT "
                f"because prerequisite criterion ({', '.join(crit_def.depends_on if crit_def else [])}) was not satisfied."
            )
        elif raw_sec_fb:
            fb_text = raw_sec_fb
        else:
            if lbl == Label.FULL_CREDIT.value:
                fb_text = f"Full credit awarded. Evidence: \"{ev_text[:180]}\"" if ev_text else "Full credit awarded."
            elif lbl == Label.PARTIAL_CREDIT.value:
                fb_text = (
                    f"Partial credit awarded based on \"{ev_text[:180]}\"; some details required by '{desc}' were incomplete."
                    if ev_text else f"Partial credit awarded for '{desc}'."
                )
            elif lbl == Label.MISCONCEPTION.value:
                fb_text = (
                    f"Misconception detected in \"{ev_text[:180]}\" relative to '{desc}'."
                    if ev_text else f"Misconception detected relative to '{desc}'."
                )
            else:
                fb_text = f"No sufficient evidence found in the submission for: {desc}"

        crit_entry["criterion_description"] = crit_def.description if crit_def else cid
        crit_entry["weight"] = crit_def.weight if crit_def else 0.0
        crit_entry["confidence"] = best_c.confidence if best_c else 0.0
        crit_entry["capped"] = is_capped
        crit_entry["evidence_text"] = ev_text
        crit_entry["feedback"] = fb_text
        crit_entry["flags"] = flags_list

    if score_res.needs_review and not review_reasons:
        review_reasons.append("One or more criteria require manual verification.")

    score_data["review_reasons"] = review_reasons
    score_data["rubric_title"] = rubric.title
    score_data["question"] = rubric_meta.get("question", "")
    state["enriched_score_data"] = score_data
    state["score"] = score_res

    if score_res.needs_review:
        state["status"] = JobStatus.NEEDS_REVIEW
    return state


@track_stage("annotate", JobStatus.ANNOTATING)
def node_annotate(state: PipelineState):
    from autorubric.annotation import annotate
    pdf_bytes = annotate(state["pdf_bytes"], state["score"])
        
    # Save the annotated pdf to the volume
    import os
    
    doc_id = state.get("doc_id", "unknown")
    os.makedirs(config.UPLOADS_DIR, exist_ok=True)
    pdf_path = os.path.join(config.UPLOADS_DIR, f"{doc_id}_annotated.pdf")
    
    with open(pdf_path, "wb") as f:
        f.write(pdf_bytes)
        
    state["annotated_pdf"] = pdf_path
    if state["status"] != JobStatus.NEEDS_REVIEW:
        state["status"] = JobStatus.DONE
    return state
