"""Minimal FastAPI inference service for running AutoRubric DeBERTa on Google Colab GPU.

Run in Colab after mounting Google Drive and pointing CHECKPOINT_DIR to your checkpoint folder:
    CHECKPOINT_DIR=/content/drive/MyDrive/AutoRubric/checkpoint \
    REMOTE_EVALUATOR_TOKEN=your-secret-token \
    uvicorn colab_inference_server:app --host 0.0.0.0 --port 8000
"""

import hmac
import json
import os
from pathlib import Path
from typing import Dict, List, Optional

import torch
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel
from transformers import AutoModelForSequenceClassification, AutoTokenizer

DEFAULT_LABEL_MAP: Dict[int, str] = {
    0: "FULL_CREDIT",
    1: "PARTIAL_CREDIT",
    2: "MISCONCEPTION",
    3: "NO_CREDIT",
}

app = FastAPI(title="AutoRubric Colab DeBERTa Inference", version="1.0.0")

_MODEL = None
_TOKENIZER = None
_ID2LABEL: Dict[int, str] = DEFAULT_LABEL_MAP.copy()
_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


class RemoteEvalPair(BaseModel):
    prop_id: str
    criterion_id: str
    proposition_text: str
    criterion_text: str
    question_text: Optional[str] = None
    reference_answer: Optional[str] = None


class ClassifyRequest(BaseModel):
    pairs: List[RemoteEvalPair]


RemoteEvalPair.model_rebuild()
ClassifyRequest.model_rebuild()


def _verify_token(authorization: Optional[str] = Header(None)) -> None:
    expected = os.environ.get("REMOTE_EVALUATOR_TOKEN", "").strip()
    if not expected:
        return
    expected_header = f"Bearer {expected}"
    if not authorization or not hmac.compare_digest(authorization, expected_header):
        raise HTTPException(status_code=401, detail="Invalid or missing Bearer token")


def _load_model():
    global _MODEL, _TOKENIZER, _ID2LABEL
    if _MODEL is not None:
        return _MODEL, _TOKENIZER, _ID2LABEL

    ckpt_dir = Path(os.environ.get("CHECKPOINT_DIR", "./checkpoint"))
    if not ckpt_dir.is_dir():
        raise RuntimeError(f"CHECKPOINT_DIR not found: {ckpt_dir}")

    _TOKENIZER = AutoTokenizer.from_pretrained(str(ckpt_dir))
    _MODEL = AutoModelForSequenceClassification.from_pretrained(str(ckpt_dir)).float().to(_DEVICE)
    _MODEL.eval()

    label_map_path = ckpt_dir / "label_map.json"
    if label_map_path.exists():
        raw_map = json.loads(label_map_path.read_text(encoding="utf-8")).get("id2label", {})
        if raw_map:
            _ID2LABEL = {int(k): str(v) for k, v in raw_map.items()}
    elif getattr(_MODEL.config, "id2label", None):
        cfg_map = {int(k): str(v) for k, v in _MODEL.config.id2label.items()}
        if set(cfg_map.values()) == set(DEFAULT_LABEL_MAP.values()):
            _ID2LABEL = cfg_map
    return _MODEL, _TOKENIZER, _ID2LABEL


def _format_text_a(pair: RemoteEvalPair) -> str:
    crit = (pair.criterion_text or "").strip()
    q = (pair.question_text or "").strip()
    ref = (pair.reference_answer or "").strip()
    parts = []
    if q:
        parts.append(f"Question: {q}")
    if crit:
        parts.append(f"Rubric Criterion: {crit}" if q or ref else crit)
    if ref:
        parts.append(f"Reference Answer: {ref}")
    return " | ".join(parts)


@app.get("/health")
def health():
    try:
        model, _, id2label = _load_model()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {
        "status": "ok",
        "device": _DEVICE,
        "cuda_available": torch.cuda.is_available(),
        "checkpoint_dir": os.environ.get("CHECKPOINT_DIR", "./checkpoint"),
        "architecture": model.config.architectures[0] if getattr(model.config, "architectures", None) else None,
        "taxonomy": [id2label[k] for k in sorted(id2label.keys())],
    }


@app.post("/classify", dependencies=[Depends(_verify_token)])
def classify(req: ClassifyRequest):
    if not req.pairs:
        return {"predictions": []}

    model, tokenizer, id2label = _load_model()
    batch_size = int(os.environ.get("EVALUATOR_BATCH_SIZE", "16"))
    temperature = float(os.environ.get("EVALUATOR_TEMPERATURE", "1.0"))
    max_length = int(os.environ.get("EVALUATOR_MAX_LENGTH", "512"))
    num_special = tokenizer.num_special_tokens_to_add(pair=True)
    budget = max(16, max_length - num_special)

    predictions = []
    for i in range(0, len(req.pairs), batch_size):
        batch = req.pairs[i : i + batch_size]
        encoded_features = []
        for p in batch:
            text_a = _format_text_a(p)
            text_b = (p.proposition_text or "").strip()
            if not text_a or not text_b:
                raise HTTPException(status_code=400, detail=f"Empty text for {p.prop_id}/{p.criterion_id}")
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

        padded = tokenizer.pad(encoded_features, padding=True, return_tensors="pt")
        encodings = {k: (v.to(_DEVICE) if hasattr(v, "to") else v) for k, v in padded.items()}
        with torch.no_grad():
            logits = model(**encodings).logits.float()
            probs = torch.softmax(logits / max(temperature, 1e-4), dim=-1)
            confs, preds = torch.max(probs, dim=-1)

        for p, pred_idx, conf, prob_vec in zip(
            batch, preds.cpu().tolist(), confs.cpu().tolist(), probs.cpu().tolist()
        ):
            prob_dict = {id2label[idx]: round(float(prob_vec[idx]), 6) for idx in sorted(id2label.keys())}
            predictions.append({
                "prop_id": p.prop_id,
                "criterion_id": p.criterion_id,
                "label": id2label.get(pred_idx, "NO_CREDIT"),
                "confidence": round(float(conf), 4),
                "probabilities": prob_dict,
            })

    return {"predictions": predictions}
