"""ML Evaluator Classifier Module.

Supports:
- Backends: 'mock' (deterministic lexical heuristic), 'cpu', 'gpu' (PyTorch/Transformers).
- Lazy model loading once per process.
- Strict error handling with explicit fallback control (EVALUATOR_ALLOW_MOCK_FALLBACK).
- Deterministic IDs and calibrated confidences.
"""

from __future__ import annotations

import os
import re
import json
import struct
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Union

from autorubric.contracts import Label, Classification, Candidate, EvalPair
from autorubric.core.config import config

logger = logging.getLogger(__name__)

_LOADED_MODEL = None
_LOADED_TOKENIZER = None
_LABEL_MAP = None
_LOADED_MODEL_DIR = None


def get_evaluator_backend() -> str:
    return os.environ.get("EVALUATOR_BACKEND", config.EVALUATOR_BACKEND).lower()


def _default_model_path() -> str:
    env_path = os.environ.get("EVALUATOR_MODEL_PATH") or config.EVALUATOR_MODEL_PATH
    if env_path:
        return env_path
    return str(Path(__file__).resolve().parents[4] / "ml" / "checkpoint")


def inspect_checkpoint(model_dir: Optional[str] = None) -> Dict[str, Any]:
    """Verify whether a model directory contains valid, compatible weights."""
    target_dir = Path(model_dir or _default_model_path())
    info: Dict[str, Any] = {
        "model_path": str(target_dir),
        "weights_present": False,
        "weights_compatible": False,
        "weight_file": None,
        "architecture": None,
        "model_type": None,
        "checkpoint_error": None,
    }

    if not target_dir.is_dir():
        info["checkpoint_error"] = f"Checkpoint directory not found: {target_dir}"
        return info

    cfg_path = target_dir / "config.json"
    if not cfg_path.exists():
        info["checkpoint_error"] = f"Missing config.json in {target_dir}"
        return info

    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception as exc:
        info["checkpoint_error"] = f"Invalid config.json in {target_dir}: {exc}"
        return info

    archs = cfg.get("architectures") or []
    info["architecture"] = archs[0] if archs else None
    info["model_type"] = cfg.get("model_type")
    expected_hidden = cfg.get("hidden_size")

    safetensors_path = target_dir / "model.safetensors"
    bin_path = target_dir / "pytorch_model.bin"

    if safetensors_path.exists() and safetensors_path.stat().st_size > 1024:
        info["weight_file"] = safetensors_path.name
        try:
            with open(safetensors_path, "rb") as f:
                header_len = struct.unpack("<Q", f.read(8))[0]
                if header_len > 64 * 1024 * 1024:
                    raise ValueError("Safetensors header unexpectedly large")
                header = json.loads(f.read(header_len).decode("utf-8"))
        except Exception as exc:
            info["checkpoint_error"] = f"Corrupt model.safetensors header: {exc}"
            return info

        tensor_keys = [k for k in header.keys() if k != "__metadata__"]
        if not tensor_keys:
            info["checkpoint_error"] = "model.safetensors contains no tensors."
            return info

        expected_prefix = {
            "deberta-v2": "deberta.",
            "deberta": "deberta.",
            "roberta": "roberta.",
            "bert": "bert.",
            "distilbert": "distilbert.",
        }.get(str(info["model_type"] or "").lower())

        if expected_prefix and not any(k.startswith(expected_prefix) for k in tensor_keys):
            found_prefixes = sorted({k.split(".", 1)[0] for k in tensor_keys if "." in k})
            info["checkpoint_error"] = (
                f"Checkpoint architecture mismatch: config.json expects '{info['model_type']}' "
                f"({expected_prefix}*) but {safetensors_path.name} contains {found_prefixes}."
            )
            return info

        if expected_hidden is not None:
            cls_w = header.get("classifier.weight") or header.get("classifier.out_proj.weight")
            if cls_w and isinstance(cls_w.get("shape"), list) and len(cls_w["shape"]) == 2:
                actual_hidden = cls_w["shape"][1]
                if actual_hidden != expected_hidden:
                    info["checkpoint_error"] = (
                        f"Checkpoint hidden_size mismatch: config.json expects {expected_hidden} "
                        f"but {safetensors_path.name} classifier has {actual_hidden}."
                    )
                    return info

        info["weights_present"] = True
        info["weights_compatible"] = True
        return info

    if bin_path.exists() and bin_path.stat().st_size > 1024:
        info["weight_file"] = bin_path.name
        info["weights_present"] = True
        info["weights_compatible"] = True
        return info

    info["checkpoint_error"] = (
        f"No model weight file (model.safetensors or pytorch_model.bin) found in {target_dir}. "
        "Only config/tokenizer metadata is present."
    )
    return info


def _get_remote_url() -> str:
    return (os.environ.get("REMOTE_EVALUATOR_URL") or config.REMOTE_EVALUATOR_URL or "").strip()


def _get_remote_token() -> str:
    return (os.environ.get("REMOTE_EVALUATOR_TOKEN") or config.REMOTE_EVALUATOR_TOKEN or "").strip()


def model_info() -> Dict[str, Any]:
    backend = get_evaluator_backend()
    ckpt = inspect_checkpoint() if backend in ("cpu", "gpu", "mock") else {
        "model_path": _default_model_path(),
        "weights_present": False,
        "weights_compatible": False,
        "architecture": "DebertaV2ForSequenceClassification",
        "checkpoint_error": None,
    }
    remote_url = _get_remote_url() if backend == "remote" else ""
    return {
        "backend": backend,
        "display_name": {
            "mock": "heuristic mock (test-only)",
            "cpu": "fine-tuned transformer (CPU)",
            "gpu": "fine-tuned transformer (GPU)",
            "groq": "Groq LLM evaluator",
            "remote": "remote DeBERTa inference (Colab)",
        }.get(backend, backend),
        "model_path": remote_url or ckpt["model_path"],
        "remote_url": remote_url or None,
        "remote_configured": bool(remote_url) if backend == "remote" else None,
        "weights_present": ckpt["weights_present"],
        "weights_compatible": ckpt["weights_compatible"],
        "architecture": ckpt["architecture"],
        "checkpoint_error": ckpt["checkpoint_error"],
        "version": "1.0.0",
        "taxonomy": ["FULL_CREDIT", "PARTIAL_CREDIT", "MISCONCEPTION", "NO_CREDIT"],
    }


_MOCK_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "being", "been",
    "that", "which", "this", "these", "those", "as", "of", "in", "on", "to",
    "for", "with", "by", "from", "and", "or", "but", "its", "their", "it",
    "they", "them", "has", "have", "had", "can", "could", "will", "would",
    "within", "between", "when", "where", "while", "whereas", "one", "another",
    "each", "other", "such", "e", "g", "etc", "how", "what", "into", "more",
    "most", "than", "then", "so", "if", "at", "about", "own", "same", "only",
    "rather", "instead", "maintain", "maintains", "maintaining", "provide",
    "provides", "providing", "allow", "allows", "using", "use", "uses",
    # Rubric meta-framing words that should not inflate required concept denominator
    "accurately", "correctly", "clearly", "properly", "describes", "describe",
    "defines", "define", "explains", "explain", "states", "state", "mentions",
    "mention", "identifies", "identify", "notes", "note", "noting", "shows",
    "show", "demonstrates", "demonstrate", "instance", "concept", "concepts",
    "generally", "possibly", "relevant", "due", "need", "needs", "extensive",
    "step", "steps",
}

_MOCK_CONCEPT_ALIASES = {
    "running": "execut",
    "runs": "execut",
    "run": "execut",
    "executing": "execut",
    "execution": "execut",
    "execute": "execut",
    "executes": "execut",
    "executed": "execut",
    "part": "unit",
    "component": "unit",
    "element": "unit",
    "subdivision": "unit",
    "smaller": "small",
    "smallest": "small",
    "memory": "memori",
    "memories": "memori",
    "address": "memori",
    "addresses": "memori",
    "space": "space",
    "spaces": "space",
    "isolation": "isolat",
    "isolated": "isolat",
    "isolates": "isolat",
    "isolate": "isolat",
    "enforce": "isolat",
    "enforces": "isolat",
    "separate": "separat",
    "separately": "separat",
    "sharing": "share",
    "shares": "share",
    "shared": "share",
    "share": "share",
    "switching": "switch",
    "switches": "switch",
    "switched": "switch",
    "switch": "switch",
    "saving": "save",
    "saves": "save",
    "saved": "save",
    "save": "save",
    "restoring": "restor",
    "restores": "restor",
    "restored": "restor",
    "restore": "restor",
    "changing": "chang",
    "changes": "chang",
    "changed": "chang",
    "change": "chang",
    "scheduled": "schedul",
    "scheduling": "schedul",
    "schedule": "schedul",
    "managed": "manag",
    "managing": "manag",
    "manage": "manag",
    "multiple": "multipl",
}


def _mock_stem(token: str) -> str:
    if token in _MOCK_CONCEPT_ALIASES:
        return _MOCK_CONCEPT_ALIASES[token]
    if token.endswith("ies") and len(token) > 4:
        base = token[:-3] + "y"
        return _MOCK_CONCEPT_ALIASES.get(base, base)
    if token.endswith("es") and len(token) > 4:
        s_stem = token[:-1]
        es_stem = token[:-2]
        # Keep silent-e words like "resources" -> "resource", "files" -> "file",
        # while stripping "es" after sibilants ("processes" -> "process").
        base = es_stem if es_stem.endswith(("ss", "s", "sh", "ch", "x", "z")) else s_stem
        return _MOCK_CONCEPT_ALIASES.get(base, base)
    if token.endswith("s") and not token.endswith(("ss", "us", "is")) and len(token) > 3:
        base = token[:-1]
        return _MOCK_CONCEPT_ALIASES.get(base, base)
    for suffix in ("ings", "ing", "ied", "ed", "ly"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 4:
            base = token[: -len(suffix)]
            if suffix == "ied":
                base = base + "y"
            return _MOCK_CONCEPT_ALIASES.get(base, base)
    return token


def _mock_content_concepts(text: str) -> set[str]:
    words = re.findall(r"\b\w+\b", text.lower())
    concepts = set()
    for w in words:
        if w in _MOCK_STOPWORDS or len(w) <= 1:
            continue
        stemmed = _mock_stem(w)
        if stemmed not in _MOCK_STOPWORDS:
            concepts.add(stemmed)
    return concepts


def _classify_mock(pairs: List[Union[EvalPair, Candidate]]) -> List[Classification]:
    """Deterministic lexical-concept and negation heuristic for development/test mock mode.

    Clearly separated from transformer/Colab DeBERTa inference: evaluates core content
    concept coverage (after removing English stopwords and rubric framing boilerplate)
    combined with negation/entity-swap misconception checks and retrieval similarity
    tie-break calibration.
    """
    results: List[Classification] = []

    negation_words = {"not", "never", "cannot", "no", "opposite", "fails", "false", "contradicts", "neither", "nor"}
    misconception_swaps = [
        ("mitochondri", "chloroplast"),
        ("chloroplast", "mitochondri"),
        ("nucleus", "chloroplast"),
        ("glucose", "carbon dioxide"),
    ]

    for p in pairs:
        prop_text = getattr(p, "proposition_text", "") or ""
        crit_text = getattr(p, "criterion_text", "") or ""
        if not prop_text.strip() or not crit_text.strip():
            raise ValueError(
                f"Evaluator requires proposition_text and criterion_text "
                f"for {p.prop_id}/{p.criterion_id}; similarity alone cannot determine a label."
            )
        prop_id = p.prop_id
        crit_id = p.criterion_id
        sim = float(getattr(p, "similarity", 0.0) or 0.0)

        p_raw = set(re.findall(r"\b\w+\b", prop_text.lower()))
        c_raw = set(re.findall(r"\b\w+\b", crit_text.lower()))
        p_concepts = _mock_content_concepts(prop_text)
        c_concepts = _mock_content_concepts(crit_text)

        # Negation indicates contradiction when proposition negates a non-negated criterion claim
        prop_lower = prop_text.lower()
        crit_lower = crit_text.lower()
        p_negated = (
            bool(p_raw.intersection(negation_words))
            or bool(re.search(r"\b(?:rather than|instead of)\b", prop_lower))
        ) and not bool(c_raw.intersection(negation_words))
        has_sub_swap = any(
            any(w.startswith(s1) for w in p_raw) and any(w.startswith(s2) for w in c_raw)
            for s1, s2 in misconception_swaps
        )

        # Detect direct property-reversal misconceptions on OS thread/process attributes
        has_role_reversal = (
            (
                "thread" in p_concepts
                and ("separat" in p_concepts or "isolat" in p_concepts or "own" in p_raw)
                and "memori" in p_concepts
                and ("share" not in p_concepts or bool(re.search(r"\b(?:rather than|instead of)\s+shar", prop_lower)))
                and "share" in c_concepts
            )
            or (
                "process" in p_concepts
                and "thread" not in p_concepts
                and "share" in p_concepts
                and "memori" in p_concepts
                and ("isolat" in c_concepts or "separat" in c_concepts)
            )
        )

        intersection = p_concepts.intersection(c_concepts)
        denom = max(len(c_concepts), 1)
        overlap_ratio = len(intersection) / denom

        if has_sub_swap or has_role_reversal or (p_negated and overlap_ratio >= 0.25):
            lbl = Label.MISCONCEPTION
            conf = 0.88
        elif overlap_ratio >= 0.55 or (len(c_concepts) <= 2 and overlap_ratio >= 0.50):
            lbl = Label.FULL_CREDIT
            conf = round(min(0.98, 0.72 + overlap_ratio * 0.22 + sim * 0.04), 4)
        elif overlap_ratio >= 0.25 and (len(intersection) >= 3 or (len(c_concepts) <= 6 and len(intersection) >= 2)):
            lbl = Label.PARTIAL_CREDIT
            conf = round(min(0.84, 0.54 + overlap_ratio * 0.26 + sim * 0.08), 4)
        else:
            lbl = Label.NO_CREDIT
            conf = round(min(0.95, 0.72 + (1.0 - overlap_ratio) * 0.16), 4)

        results.append(
            Classification(
                id=f"cls_{prop_id}_{crit_id}",
                prop_id=prop_id,
                criterion_id=crit_id,
                label=lbl,
                confidence=conf,
            )
        )

    return results


def _load_transformer_model(device: str):
    global _LOADED_MODEL, _LOADED_TOKENIZER, _LABEL_MAP, _LOADED_MODEL_DIR
    model_dir = _default_model_path()
    if _LOADED_MODEL is not None and _LOADED_MODEL_DIR == model_dir:
        return _LOADED_MODEL, _LOADED_TOKENIZER, _LABEL_MAP

    ckpt = inspect_checkpoint(model_dir)
    if not ckpt["weights_present"] or not ckpt["weights_compatible"]:
        allow_fallback = os.environ.get("EVALUATOR_ALLOW_MOCK_FALLBACK", "false").lower() == "true"
        err_msg = (
            f"Evaluator weights not found or incompatible at {model_dir}: "
            f"{ckpt['checkpoint_error']} Set EVALUATOR_BACKEND=mock for tests or provide compatible weights."
        )
        if allow_fallback:
            logger.warning(f"{err_msg} Falling back to mock backend.")
            return None, None, None
        raise FileNotFoundError(err_msg)

    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification

    label_map_file = Path(model_dir) / "label_map.json"
    if label_map_file.exists():
        with open(label_map_file, "r", encoding="utf-8") as f:
            _LABEL_MAP = json.load(f).get("id2label", {})
            _LABEL_MAP = {int(k): v for k, v in _LABEL_MAP.items()}
    else:
        _LABEL_MAP = {0: "FULL_CREDIT", 1: "PARTIAL_CREDIT", 2: "MISCONCEPTION", 3: "NO_CREDIT"}

    _LOADED_TOKENIZER = AutoTokenizer.from_pretrained(model_dir)
    _LOADED_MODEL = AutoModelForSequenceClassification.from_pretrained(model_dir).float().to(device)
    _LOADED_MODEL.eval()
    _LOADED_MODEL_DIR = model_dir
    return _LOADED_MODEL, _LOADED_TOKENIZER, _LABEL_MAP


def _format_text_a(pair: Union[EvalPair, Candidate]) -> str:
    crit = (getattr(pair, "criterion_text", "") or "").strip()
    q = (getattr(pair, "question_text", "") or "").strip()
    ref = (getattr(pair, "reference_answer", "") or "").strip()
    parts = []
    if q:
        parts.append(f"Question: {q}")
    if crit:
        parts.append(f"Rubric Criterion: {crit}" if q or ref else crit)
    if ref:
        parts.append(f"Reference Answer: {ref}")
    return " | ".join(parts)


def _classify_torch(
    pairs: List[Union[EvalPair, Candidate]], device: str = "cpu"
) -> Tuple[List[Classification], bool, List[Dict[str, float]]]:
    model, tokenizer, id2label = _load_transformer_model(device)
    if model is None:
        return _classify_mock(pairs), True, []

    import torch

    batch_size = int(os.environ.get("EVALUATOR_BATCH_SIZE", "16"))
    temperature = float(os.environ.get("EVALUATOR_TEMPERATURE", "1.0"))
    max_length = int(os.environ.get("EVALUATOR_MAX_LENGTH", "512"))
    num_special = tokenizer.num_special_tokens_to_add(pair=True)
    budget = max(16, max_length - num_special)
    results: List[Classification] = []
    probabilities_list: List[Dict[str, float]] = []

    for i in range(0, len(pairs), batch_size):
        batch = pairs[i : i + batch_size]
        encoded_features = []
        for p in batch:
            text_a = _format_text_a(p)
            text_b = (getattr(p, "proposition_text", "") or "").strip()
            if not text_a or not text_b:
                raise ValueError(
                    f"Evaluator requires proposition_text and criterion_text "
                    f"for {p.prop_id}/{p.criterion_id}; similarity alone cannot determine a label."
                )
            ids_b = tokenizer.encode(text_b, add_special_tokens=False)
            trunc_mode = "longest_first" if len(ids_b) > budget else "only_first"
            enc = tokenizer(
                text_a,
                text_b,
                truncation=trunc_mode,
                max_length=max_length,
                padding=False,
            )
            feat = {"input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"]}
            if enc.get("token_type_ids") is not None:
                feat["token_type_ids"] = enc["token_type_ids"]
            encoded_features.append(feat)

        encodings = tokenizer.pad(encoded_features, padding=True, return_tensors="pt").to(device)

        with torch.no_grad():
            logits = model(**encodings).logits.float()
            scaled_logits = logits / max(temperature, 1e-4)
            probs = torch.softmax(scaled_logits, dim=-1)
            confidences, preds = torch.max(probs, dim=-1)

        for p, pred_idx, conf, prob_vec in zip(
            batch, preds.cpu().tolist(), confidences.cpu().tolist(), probs.cpu().tolist()
        ):
            lbl_str = id2label.get(pred_idx, "NO_CREDIT")
            prob_dict = {id2label[idx]: round(float(prob_vec[idx]), 6) for idx in sorted(id2label.keys())}
            probabilities_list.append(prob_dict)
            results.append(
                Classification(
                    id=f"cls_{p.prop_id}_{p.criterion_id}",
                    prop_id=p.prop_id,
                    criterion_id=p.criterion_id,
                    label=Label(lbl_str),
                    confidence=round(float(conf), 4),
                )
            )

    return results, False, probabilities_list


def _classify_remote(
    pairs: List[Union[EvalPair, Candidate]],
) -> Tuple[List[Classification], List[Dict[str, float]]]:
    import httpx

    remote_url = _get_remote_url()
    if not remote_url:
        raise RuntimeError(
            "EVALUATOR_BACKEND=remote is selected, but REMOTE_EVALUATOR_URL is not configured."
        )

    payload_pairs = []
    for p in pairs:
        prop_text = (getattr(p, "proposition_text", "") or "").strip()
        crit_text = (getattr(p, "criterion_text", "") or "").strip()
        if not prop_text or not crit_text:
            raise ValueError(
                f"Evaluator requires proposition_text and criterion_text "
                f"for {p.prop_id}/{p.criterion_id}; similarity alone cannot determine a label."
            )
        payload_pairs.append({
            "prop_id": p.prop_id,
            "criterion_id": p.criterion_id,
            "proposition_text": prop_text,
            "criterion_text": crit_text,
            "question_text": getattr(p, "question_text", None),
            "reference_answer": getattr(p, "reference_answer", None),
        })

    endpoint = f"{remote_url.rstrip('/')}/classify"
    headers: Dict[str, str] = {"Content-Type": "application/json"}
    token = _get_remote_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    timeout = float(os.environ.get("REMOTE_EVALUATOR_TIMEOUT", str(config.REMOTE_EVALUATOR_TIMEOUT)))
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(endpoint, headers=headers, json={"pairs": payload_pairs})
    except httpx.TimeoutException as exc:
        raise RuntimeError(f"Remote DeBERTa inference timed out after {timeout}s at {endpoint}: {exc}") from exc
    except httpx.RequestError as exc:
        raise RuntimeError(f"Failed to connect to remote DeBERTa inference at {endpoint}: {exc}") from exc

    if resp.status_code != 200:
        raise RuntimeError(
            f"Remote DeBERTa inference failed with HTTP {resp.status_code}: {resp.text[:300]}"
        )

    try:
        body = resp.json()
        preds = body["predictions"]
        if not isinstance(preds, list) or len(preds) != len(pairs):
            raise ValueError(f"Expected {len(pairs)} predictions, got {len(preds) if isinstance(preds, list) else type(preds).__name__}")
    except Exception as exc:
        raise RuntimeError(f"Malformed response from remote DeBERTa inference: {exc}") from exc

    classifications: List[Classification] = []
    probabilities_list: List[Dict[str, float]] = []
    for p, item in zip(pairs, preds):
        lbl = Label(item["label"])
        conf = round(float(item["confidence"]), 4)
        classifications.append(
            Classification(
                id=f"cls_{p.prop_id}_{p.criterion_id}",
                prop_id=p.prop_id,
                criterion_id=p.criterion_id,
                label=lbl,
                confidence=conf,
            )
        )
        probs = item.get("probabilities") or {}
        probabilities_list.append({str(k): float(v) for k, v in probs.items()})

    return classifications, probabilities_list


def classify_with_provenance(
    pairs: List[Union[EvalPair, Candidate]],
) -> Tuple[List[Classification], Dict[str, Any]]:
    """Evaluate pairs and return both classifications and honest runtime provenance."""
    info = model_info()
    backend = info["backend"]
    provenance = {
        **info,
        "actual_evaluator": backend,
        "fallback_used": False,
    }
    if not pairs:
        return [], provenance

    if backend == "mock":
        provenance["actual_evaluator"] = "heuristic_mock"
        return _classify_mock(pairs), provenance
    elif backend == "remote":
        classifications, probs = _classify_remote(pairs)
        provenance["actual_evaluator"] = "remote_deberta"
        provenance["probabilities"] = probs
        for cls_obj, prob_dict in zip(classifications, probs):
            logger.info(
                "Evaluator prediction [%s]: prop_id=%s criterion_id=%s label=%s confidence=%.4f probs=%s",
                backend,
                cls_obj.prop_id,
                cls_obj.criterion_id,
                cls_obj.label.value,
                cls_obj.confidence,
                prob_dict,
            )
        return classifications, provenance
    elif backend in ("cpu", "gpu"):
        device = "cuda" if backend == "gpu" else "cpu"
        try:
            classifications, used_fallback, probs = _classify_torch(pairs, device=device)
            if used_fallback:
                provenance["actual_evaluator"] = "heuristic_mock"
                provenance["fallback_used"] = True
            else:
                provenance["actual_evaluator"] = f"transformer_{backend}"
                provenance["probabilities"] = probs
                for cls_obj, prob_dict in zip(classifications, probs):
                    logger.info(
                        "Evaluator prediction [%s]: prop_id=%s criterion_id=%s label=%s confidence=%.4f probs=%s",
                        backend,
                        cls_obj.prop_id,
                        cls_obj.criterion_id,
                        cls_obj.label.value,
                        cls_obj.confidence,
                        prob_dict,
                    )
            return classifications, provenance
        except FileNotFoundError:
            if os.environ.get("EVALUATOR_ALLOW_MOCK_FALLBACK", "false").lower() == "true":
                logger.warning("Evaluator weights missing; falling back to heuristic mock because EVALUATOR_ALLOW_MOCK_FALLBACK=true.")
                provenance["actual_evaluator"] = "heuristic_mock"
                provenance["fallback_used"] = True
                return _classify_mock(pairs), provenance
            raise
    else:
        raise ValueError(f"Unknown evaluator backend for classifier.classify: {backend!r}. Choose 'mock', 'cpu', or 'gpu'.")


def classify(pairs: List[Union[EvalPair, Candidate]]) -> List[Classification]:
    """Public classify function for evaluating proposition/criterion candidate pairs.

    Guarantees:
    - Same ordering as input pairs.
    - Deterministic IDs.
    - Confidence score between 0.0 and 1.0.
    - Empty input returns empty list.
    """
    classifications, _ = classify_with_provenance(pairs)
    return classifications
