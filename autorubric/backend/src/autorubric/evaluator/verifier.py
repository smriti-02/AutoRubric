"""Secondary AI grading verification and auditable decision policy for AutoRubric.

Primary transformer (DeBERTa) inference remains the first-stage classifier. When
ENABLE_GROQ_VERIFICATION=true, this module reviews each criterion independently
using Groq's OpenAI-compatible endpoint, verifies cited student evidence against
extracted visible propositions, rejects hallucinated quotes, respects security
and trust constraints, and resolves disagreements via an explicit decision policy.

Developer diagnostics are logged server-side only; teacher-facing explanations
and labels must never disclose internal model names, providers, or disagreements.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from pydantic import BaseModel, Field

from autorubric.audit.rules import check_hidden_text, check_injection_phrase, check_label_name, check_obfuscated_text
from autorubric.contracts import Classification, Label, Proposition, Rubric, Token
from autorubric.core.config import config
from autorubric.core.logging import get_logger
from autorubric.evaluator.groq_evaluator import get_endpoint_and_models, get_groq_api_key

logger = get_logger(__name__)


def is_groq_verification_enabled() -> bool:
    return os.environ.get(
        "ENABLE_GROQ_VERIFICATION",
        "true" if config.ENABLE_GROQ_VERIFICATION else "false",
    ).strip().lower() == "true"


class SecondaryCriterionReview(BaseModel):
    criterion_id: str
    suggested_label: Label
    suggested_marks: float = Field(ge=0.0)
    confidence: float = Field(ge=0.0, le=1.0)
    supporting_evidence: str = ""
    explanation: str = ""
    agrees_with_primary: bool = True
    disagreement_reason: str = ""


class CriterionVerificationRecord(BaseModel):
    criterion_id: str
    primary_label: Label
    primary_confidence: float
    primary_probabilities: Dict[str, float] = Field(default_factory=dict)
    secondary_label: Optional[Label] = None
    secondary_marks: Optional[float] = None
    secondary_confidence: Optional[float] = None
    secondary_agrees: Optional[bool] = None
    disagreement_reason: str = ""
    evidence_verified: bool = False
    grounded_prop_id: Optional[str] = None
    resolved_label: Label
    resolved_confidence: float
    decision_policy: str
    teacher_explanation: str = ""


def _normalize_for_match(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", (text or "").lower())).strip()


def _verify_evidence_in_submission(
    evidence_quote: str,
    visible_propositions: List[Proposition],
    full_visible_text: str,
) -> Tuple[bool, Optional[Proposition], str]:
    """Verify whether a claimed quote is genuinely present in extracted visible student text.

    Returns (is_verified, matching_proposition, sanitized_evidence_text).
    """
    quote = (evidence_quote or "").strip()
    if not quote or not visible_propositions:
        return False, None, ""

    norm_quote = _normalize_for_match(quote)
    if not norm_quote:
        return False, None, ""

    quote_words = [w for w in norm_quote.split() if w]
    norm_full = _normalize_for_match(full_visible_text)

    best_prop: Optional[Proposition] = None
    best_score = 0.0
    exact_contained = norm_quote in norm_full

    for prop in visible_propositions:
        norm_prop = _normalize_for_match(prop.text)
        if not norm_prop:
            continue
        if norm_quote in norm_prop or (len(norm_prop) >= 12 and norm_prop in norm_quote):
            return True, prop, prop.text.strip()
        prop_words = set(norm_prop.split())
        q_set = set(quote_words)
        if q_set:
            overlap = len(q_set & prop_words) / len(q_set)
            if overlap > best_score:
                best_score = overlap
                best_prop = prop

    # Allow minor punctuation/spacing differences only when a high fraction of words
    # (and at least 3 content words, or >=75% for short quotes) appear in a real visible proposition
    if exact_contained and best_prop is not None:
        return True, best_prop, best_prop.text.strip()

    if best_prop is not None and (
        (len(quote_words) >= 4 and best_score >= 0.70)
        or (len(quote_words) <= 3 and best_score >= 0.99)
    ):
        return True, best_prop, best_prop.text.strip()

    # Cross-clause span check: segmenter may strip leading conjunctions ("and"/"but")
    # when splitting adjacent propositions, so check content words across full visible text.
    q_content = [
        w for w in quote_words
        if w not in {"and", "but", "whereas", "or", "the", "a", "an", "of", "in", "to", "for", "with"}
    ] or quote_words
    full_words = set(norm_full.split())
    if best_prop is not None and len(q_content) >= 3:
        matched_in_full = sum(1 for w in q_content if w in full_words)
        if matched_in_full / len(q_content) >= 0.85:
            return True, best_prop, best_prop.text.strip()

    return False, None, ""


def _strip_internal_mentions(text: str) -> str:
    """Scrub accidental model/provider mentions from LLM-authored teacher explanations."""
    cleaned = (text or "").strip()
    if not cleaned:
        return ""
    replacements = [
        (r"\b(?:deberta(?:[- ]v\d+(?:[- ]base)?)?|groq|grok|openai|llama[-.\d]*|gpt[-.\w]*|qwen[-.\w]*)\b", "AutoRubric"),
        (r"\b(?:primary classifier|primary model|secondary evaluator|secondary verifier|colab)\b", "AutoRubric"),
    ]
    for pattern, repl in replacements:
        cleaned = re.sub(pattern, repl, cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _parse_and_validate_secondary_response(
    raw_content: str,
    rubric: Rubric,
    primary_by_crit: Dict[str, Classification],
) -> Dict[str, SecondaryCriterionReview]:
    """Parse JSON from secondary verifier and clamp marks to [0, criterion.weight]."""
    text = (raw_content or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    parsed = json.loads(text)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("reviews"), list):
        raise ValueError("Secondary verifier payload must be a JSON object with a 'reviews' list.")

    crit_map = {c.id: c for c in rubric.criteria}
    reviews: Dict[str, SecondaryCriterionReview] = {}

    for item in parsed["reviews"]:
        if not isinstance(item, dict):
            continue
        cid = str(item.get("criterion_id") or "").strip()
        if cid not in crit_map or cid in reviews:
            continue
        crit = crit_map[cid]

        raw_label = str(item.get("suggested_label") or "").strip().upper()
        try:
            suggested_label = Label(raw_label)
        except ValueError as exc:
            raise ValueError(f"Invalid suggested_label {raw_label!r} for {cid}") from exc

        raw_marks = item.get("suggested_marks", 0.0)
        if isinstance(raw_marks, bool) or not isinstance(raw_marks, (int, float)):
            raise ValueError(f"Invalid suggested_marks {raw_marks!r} for {cid}")
        clamped_marks = round(min(max(0.0, float(raw_marks)), float(crit.weight)), 4)

        raw_conf = item.get("confidence", 0.5)
        if isinstance(raw_conf, bool) or not isinstance(raw_conf, (int, float)):
            raise ValueError(f"Invalid confidence {raw_conf!r} for {cid}")
        clamped_conf = round(min(max(0.0, float(raw_conf)), 1.0), 4)

        primary_lbl = primary_by_crit[cid].label if cid in primary_by_crit else Label.NO_CREDIT
        agrees_raw = item.get("agrees_with_primary")
        agrees = bool(agrees_raw) if isinstance(agrees_raw, bool) else (suggested_label == primary_lbl)

        reviews[cid] = SecondaryCriterionReview(
            criterion_id=cid,
            suggested_label=suggested_label,
            suggested_marks=clamped_marks,
            confidence=clamped_conf,
            supporting_evidence=str(item.get("supporting_evidence") or "").strip(),
            explanation=str(item.get("explanation") or "").strip(),
            agrees_with_primary=agrees,
            disagreement_reason=str(item.get("disagreement_reason") or "").strip(),
        )

    return reviews


def _prop_is_security_flagged(prop: Proposition, tokens_by_id: Dict[str, Token]) -> bool:
    return bool(
        check_hidden_text(prop, tokens_by_id)
        or check_obfuscated_text(prop.text)
        or check_injection_phrase(prop.text)
        or check_label_name(prop.text)
    )


def resolve_criterion_decision(
    *,
    criterion_id: str,
    primary_cls: Optional[Classification],
    primary_probs: Dict[str, float],
    secondary: Optional[SecondaryCriterionReview],
    evidence_verified: bool,
    submission_trusted: bool,
) -> Tuple[Label, float, str, str]:
    """Resolve primary classification and secondary verification via explicit auditable policy.

    Returns (final_label, final_confidence, policy_code, teacher_explanation).
    """
    p_label = primary_cls.label if primary_cls else Label.NO_CREDIT
    p_conf = float(primary_cls.confidence) if primary_cls else 0.0

    # Security policy stays strictly authoritative: flagged/untrusted submissions can NEVER be upgraded
    if not submission_trusted:
        return (
            p_label,
            round(p_conf, 4),
            "security_untrusted_locked",
            "Flagged during security check; marks withheld pending manual review.",
        )

    if secondary is None:
        return p_label, round(p_conf, 4), "fallback_primary_unavailable", ""

    s_label = secondary.suggested_label
    s_conf = float(secondary.confidence)
    clean_expl = _strip_internal_mentions(secondary.explanation)

    # Reject hallucinated/ungrounded evidence for credit-bearing evaluations
    if s_label in (Label.FULL_CREDIT, Label.PARTIAL_CREDIT) and not evidence_verified:
        logger.warning(
            "Rejected secondary credit upgrade for criterion %s: supporting evidence not grounded in submission.",
            criterion_id,
        )
        return p_label, round(p_conf, 4), "rejected_ungrounded_evidence", ""

    # Agreement between primary and secondary
    if s_label == p_label:
        blended_conf = round(min(0.99, max(0.0, 0.4 * p_conf + 0.6 * s_conf)), 4)
        return p_label, blended_conf, "agreed", clean_expl

    # Disagreement: require strong grounded confidence before adjusting away from primary
    if s_conf < 0.65 and p_conf >= 0.65:
        return p_label, round(p_conf, 4), "kept_primary_low_secondary_conf", ""

    p_prob_for_s = float(primary_probs.get(s_label.value, 0.0))

    # Upgrade case (e.g. out-of-domain primary PARTIAL_CREDIT collapse on complete/partial student answer)
    credit_rank = {
        Label.NO_CREDIT: 0,
        Label.MISCONCEPTION: 0,
        Label.PARTIAL_CREDIT: 1,
        Label.FULL_CREDIT: 2,
    }
    if credit_rank[s_label] > credit_rank[p_label]:
        if s_conf >= 0.70 and evidence_verified:
            cal_conf = round(min(0.95, max(0.55, 0.80 * s_conf + 0.20 * max(p_prob_for_s, 0.25))), 4)
            return s_label, cal_conf, "accepted_verified_upgrade", clean_expl
        return p_label, round(p_conf, 4), "kept_primary_insufficient_upgrade_conf", ""

    # Downgrade / misconception correction (e.g. primary gave PARTIAL_CREDIT to factual misconception)
    if s_label in (Label.NO_CREDIT, Label.MISCONCEPTION):
        if s_conf >= 0.72 and p_conf < 0.85:
            cal_conf = round(min(0.95, max(0.60, 0.80 * s_conf + 0.20 * p_prob_for_s)), 4)
            return s_label, cal_conf, "accepted_downgrade_or_misconception", clean_expl
        if p_conf >= 0.85 and p_label == Label.FULL_CREDIT and s_conf < 0.90:
            return Label.PARTIAL_CREDIT, round(0.5 * (p_conf + s_conf), 4), "tempered_disagreement_partial", clean_expl
        if s_conf >= 0.80:
            return s_label, round(min(0.95, s_conf * 0.9), 4), "accepted_high_conf_downgrade", clean_expl
        return p_label, round(p_conf, 4), "kept_primary_confident", ""

    # Remaining label swap (e.g. MISCONCEPTION <-> NO_CREDIT)
    if s_conf >= 0.70:
        return s_label, round(min(0.95, s_conf * 0.9), 4), "accepted_secondary_label", clean_expl
    return p_label, round(p_conf, 4), "kept_primary_tiebreak", ""


async def _request_groq_verification(
    *,
    rubric: Rubric,
    question: str,
    reference_answer: str,
    visible_propositions: List[Proposition],
    criterion_contexts: List[Dict[str, Any]],
) -> tuple[str, str]:
    """Call Groq endpoint to review each criterion and return (raw_json_str, model_name)."""
    key = get_groq_api_key()
    if not key:
        raise RuntimeError("GROQ_API_KEY is not configured for secondary grading verification.")

    endpoint, candidate_models = get_endpoint_and_models(key)
    timeout = float(os.environ.get("GROQ_VERIFICATION_TIMEOUT", str(config.GROQ_VERIFICATION_TIMEOUT)))

    visible_text_blocks = "\n".join(f"- [{p.id}] {p.text}" for p in visible_propositions)[:10000]
    system_prompt = (
        "You are an independent academic grading verifier reviewing criterion-level assessments.\n"
        "For EACH criterion below, examine:\n"
        "1. The exam question, rubric criterion, maximum marks, and reference answer.\n"
        "2. The extracted visible student propositions and candidate evidence.\n"
        "3. The primary model's predicted label, confidence, and 4-class probabilities.\n\n"
        "VERIFICATION RULES:\n"
        "- Judge strictly from the visible student submission text provided. NEVER invent or fabricate quotes.\n"
        "- Copy supporting_evidence verbatim (exact substring or exact proposition sentence) from the student submission text, or leave supporting_evidence empty if unaddressed.\n"
        "- Award FULL_CREDIT only when the student clearly and accurately addresses the core criterion concepts (equivalent phrasing allowed).\n"
        "- Award PARTIAL_CREDIT when the student shows genuine partial understanding or addresses some required components.\n"
        "- Award MISCONCEPTION when the student asserts a factually incorrect or contradictory claim.\n"
        "- Award NO_CREDIT when the criterion is absent or irrelevant.\n"
        "- suggested_marks must be within [0, max_marks].\n\n"
        "Return ONLY valid JSON matching:\n"
        "{\n"
        '  "reviews": [\n'
        "    {\n"
        '      "criterion_id": "c1",\n'
        '      "suggested_label": "FULL_CREDIT" | "PARTIAL_CREDIT" | "MISCONCEPTION" | "NO_CREDIT",\n'
        '      "suggested_marks": 2.0,\n'
        '      "confidence": 0.92,\n'
        '      "supporting_evidence": "verbatim quote from student submission or empty string",\n'
        '      "explanation": "clear concise student-facing explanation without mentioning AI models or providers",\n'
        '      "agrees_with_primary": true,\n'
        '      "disagreement_reason": "empty string if agrees, else brief internal technical reason"\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    user_payload = {
        "assessment_title": rubric.title,
        "question": question,
        "reference_answer": reference_answer,
        "student_visible_propositions": visible_text_blocks,
        "criteria_to_review": criterion_contexts,
    }

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": candidate_models[0] if candidate_models else "llama-3.3-70b-versatile",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
        "max_tokens": 2500,
    }

    async with httpx.AsyncClient(timeout=timeout) as client:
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
                    "Secondary verification API %s with model %s: %s",
                    resp.status_code,
                    model_name,
                    resp.text[:250],
                )
            except httpx.TimeoutException:
                raise
            except Exception as exc:
                logger.warning("Secondary verification request failed with model %s: %s", model_name, exc)

        if not resp or resp.status_code != 200:
            err = f"{resp.status_code}: {resp.text[:250]}" if resp is not None else "no response"
            raise RuntimeError(f"Secondary verification failed across candidate models ({err}).")

        body = resp.json()
        return body["choices"][0]["message"]["content"], chosen_model


async def verify_grading_with_secondary_ai(
    *,
    rubric: Rubric,
    question: str,
    reference_answer: str,
    propositions: List[Proposition],
    tokens: List[Token],
    primary_classifications: List[Classification],
    primary_probabilities: Optional[List[Dict[str, float]]] = None,
    candidates: Optional[List[Any]] = None,
) -> Dict[str, Any]:
    """Run secondary verification over primary classifications and resolve final decisions.

    Never weakens security checks and degrades safely to primary classifications on error.
    """
    tokens_by_id = {t.id: t for t in tokens}
    prop_by_id = {p.id: p for p in propositions}
    visible_props = [p for p in propositions if not _prop_is_security_flagged(p, tokens_by_id) and p.text.strip()]
    any_security_violation = any(_prop_is_security_flagged(p, tokens_by_id) for p in propositions)

    sim_by_pair = {
        (c.prop_id, c.criterion_id): float(c.similarity)
        for c in (candidates or [])
    }

    # Map primary best classification & probability distribution per criterion
    primary_best_by_crit: Dict[str, Classification] = {}
    primary_probs_by_crit: Dict[str, Dict[str, float]] = {}
    probs_seq = primary_probabilities or []

    for idx, cls_obj in enumerate(primary_classifications):
        prob_dict = probs_seq[idx] if idx < len(probs_seq) else {}
        cid = cls_obj.criterion_id
        c_val = float(getattr(rubric.credit_map, cls_obj.label.name))
        c_sim = sim_by_pair.get((cls_obj.prop_id, cid), 0.0)
        prev = primary_best_by_crit.get(cid)
        if prev is None:
            primary_best_by_crit[cid] = cls_obj
            primary_probs_by_crit[cid] = prob_dict
        else:
            p_val = float(getattr(rubric.credit_map, prev.label.name))
            p_sim = sim_by_pair.get((prev.prop_id, cid), 0.0)
            if (c_val, c_sim, cls_obj.confidence) > (p_val, p_sim, prev.confidence):
                primary_best_by_crit[cid] = cls_obj
                primary_probs_by_crit[cid] = prob_dict

    # Preserve primary classifications untouched when submission fails security checks
    # or no visible text exists or key is missing / disabled
    if any_security_violation:
        logger.warning("Submission contains security violations; skipping secondary upgrades to keep security policy authoritative.")
        records = {
            c.id: CriterionVerificationRecord(
                criterion_id=c.id,
                primary_label=(primary_best_by_crit[c.id].label if c.id in primary_best_by_crit else Label.NO_CREDIT),
                primary_confidence=(primary_best_by_crit[c.id].confidence if c.id in primary_best_by_crit else 0.0),
                primary_probabilities=primary_probs_by_crit.get(c.id, {}),
                resolved_label=(primary_best_by_crit[c.id].label if c.id in primary_best_by_crit else Label.NO_CREDIT),
                resolved_confidence=(primary_best_by_crit[c.id].confidence if c.id in primary_best_by_crit else 0.0),
                decision_policy="security_untrusted_locked",
            ).model_dump()
            for c in rubric.criteria
        }
        return {
            "status": "skipped_security_flagged",
            "classifications": list(primary_classifications),
            "records": records,
            "criterion_feedback": {},
            "verified_propositions_by_crit": {},
        }

    if not visible_props:
        return {
            "status": "skipped_no_visible_evidence",
            "classifications": list(primary_classifications),
            "records": {},
            "criterion_feedback": {},
            "verified_propositions_by_crit": {},
        }

    if not get_groq_api_key():
        logger.warning("ENABLE_GROQ_VERIFICATION=true but GROQ_API_KEY is unset; keeping primary classifications.")
        return {
            "status": "fallback_missing_api_key",
            "classifications": list(primary_classifications),
            "records": {},
            "criterion_feedback": {},
            "verified_propositions_by_crit": {},
        }

    criterion_contexts = []
    for crit in rubric.criteria:
        p_cls = primary_best_by_crit.get(crit.id)
        p_prob = primary_probs_by_crit.get(crit.id, {})
        matched_prop = prop_by_id.get(p_cls.prop_id) if p_cls else None
        ev_snippet = matched_prop.text if matched_prop and not matched_prop.from_hidden_text else ""
        criterion_contexts.append({
            "criterion_id": crit.id,
            "criterion_description": crit.description,
            "max_marks": float(crit.weight),
            "candidate_student_evidence": ev_snippet,
            "primary_prediction": {
                "label": p_cls.label.value if p_cls else Label.NO_CREDIT.value,
                "confidence": p_cls.confidence if p_cls else 0.0,
                "probabilities": p_prob,
            },
        })

    try:
        raw_json, model_used = await _request_groq_verification(
            rubric=rubric,
            question=question,
            reference_answer=reference_answer,
            visible_propositions=visible_props,
            criterion_contexts=criterion_contexts,
        )
        reviews = _parse_and_validate_secondary_response(raw_json, rubric, primary_best_by_crit)
    except Exception as exc:
        logger.warning("Secondary AI verification failed (%s); falling back to primary classifications.", exc)
        return {
            "status": "fallback_error",
            "error": str(exc)[:200],
            "classifications": list(primary_classifications),
            "records": {},
            "criterion_feedback": {},
            "verified_propositions_by_crit": {},
        }

    full_visible_text = " ".join(p.text.strip() for p in visible_props)
    records: Dict[str, Any] = {}
    criterion_feedback: Dict[str, str] = {}
    verified_prop_by_crit: Dict[str, Proposition] = {}
    updated_classifications: List[Classification] = []

    # Preserve non-winning / hidden candidate classifications intact for audit, while
    # updating or adding the resolved grounded classification per criterion.
    best_cls_ids = {c.id for c in primary_best_by_crit.values()}
    crit_resolved_cls: Dict[str, Classification] = {}

    for crit in rubric.criteria:
        cid = crit.id
        p_cls = primary_best_by_crit.get(cid)
        p_prob = primary_probs_by_crit.get(cid, {})
        sec = reviews.get(cid)

        ev_verified = False
        grounded_prop: Optional[Proposition] = None
        if sec and sec.supporting_evidence:
            ev_verified, grounded_prop, _ = _verify_evidence_in_submission(
                sec.supporting_evidence, visible_props, full_visible_text
            )
        elif sec and sec.suggested_label in (Label.NO_CREDIT, Label.MISCONCEPTION):
            # When downgrading without a specific quote, try to anchor on candidate prop if visible
            if p_cls and p_cls.prop_id in prop_by_id and not prop_by_id[p_cls.prop_id].from_hidden_text:
                grounded_prop = prop_by_id[p_cls.prop_id]

        # Ensure credit-bearing labels always anchor to a verified visible proposition
        final_label, final_conf, policy_code, teacher_expl = resolve_criterion_decision(
            criterion_id=cid,
            primary_cls=p_cls,
            primary_probs=p_prob,
            secondary=sec,
            evidence_verified=ev_verified,
            submission_trusted=True,
        )

        # Anchor evidence proposition cleanly
        if final_label != p_cls.label if p_cls else True:
            anchor_prop = grounded_prop or (
                prop_by_id.get(p_cls.prop_id) if (p_cls and p_cls.prop_id in prop_by_id) else visible_props[0]
            )
        else:
            anchor_prop = (
                grounded_prop
                if (grounded_prop is not None and ev_verified)
                else (prop_by_id.get(p_cls.prop_id) if (p_cls and p_cls.prop_id in prop_by_id) else visible_props[0])
            )

        logger.info(
            "Verification resolution [model=%s]: criterion=%s primary=%s(%.3f) secondary=%s(%.3f) "
            "ev_verified=%s policy=%s final=%s(%.3f)",
            model_used,
            cid,
            p_cls.label.value if p_cls else None,
            p_cls.confidence if p_cls else 0.0,
            sec.suggested_label.value if sec else None,
            sec.confidence if sec else 0.0,
            ev_verified,
            policy_code,
            final_label.value,
            final_conf,
        )

        rec = CriterionVerificationRecord(
            criterion_id=cid,
            primary_label=p_cls.label if p_cls else Label.NO_CREDIT,
            primary_confidence=p_cls.confidence if p_cls else 0.0,
            primary_probabilities=p_prob,
            secondary_label=sec.suggested_label if sec else None,
            secondary_marks=sec.suggested_marks if sec else None,
            secondary_confidence=sec.confidence if sec else None,
            secondary_agrees=sec.agrees_with_primary if sec else None,
            disagreement_reason=sec.disagreement_reason if sec else "",
            evidence_verified=ev_verified,
            grounded_prop_id=anchor_prop.id if anchor_prop else None,
            resolved_label=final_label,
            resolved_confidence=final_conf,
            decision_policy=policy_code,
            teacher_explanation=teacher_expl,
        )
        records[cid] = rec.model_dump()

        if teacher_expl:
            criterion_feedback[cid] = teacher_expl
        if anchor_prop and (ev_verified or grounded_prop is not None):
            verified_prop_by_crit[cid] = anchor_prop

        crit_resolved_cls[cid] = Classification(
            id=f"cls_{anchor_prop.id}_{cid}" if not (p_cls and p_cls.prop_id == anchor_prop.id) else p_cls.id,
            prop_id=anchor_prop.id,
            criterion_id=cid,
            label=final_label,
            confidence=final_conf,
        )

    # Emit final classification list:
    # - Keep all non-winning hidden propositions intact for critic security enforcement
    # - Emit each criterion's resolved classification
    # - Avoid duplicate IDs cleanly
    emitted_ids: set[str] = set()
    for cid, resolved_c in crit_resolved_cls.items():
        if resolved_c.id not in emitted_ids:
            emitted_ids.add(resolved_c.id)
            updated_classifications.append(resolved_c)

    for c in primary_classifications:
        prop_obj = prop_by_id.get(c.prop_id)
        is_hidden_or_flagged = bool(prop_obj and _prop_is_security_flagged(prop_obj, tokens_by_id))
        if is_hidden_or_flagged and c.id not in emitted_ids:
            emitted_ids.add(c.id)
            updated_classifications.append(c)

    return {
        "status": "verified",
        "model_used": model_used,
        "classifications": updated_classifications,
        "records": records,
        "criterion_feedback": criterion_feedback,
        "verified_propositions_by_crit": verified_prop_by_crit,
    }
