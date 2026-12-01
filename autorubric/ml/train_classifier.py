"""Train & Evaluate Sequence-Pair Classifier for AutoRubric (DeBERTa-v3 / RoBERTa / Baselines).

Supports:
- Canonical AutoRubric CSV ingestion with strict usability filtering.
- Deterministic train/validation splitting via --split_file (never leaking held-out test data).
- Sequence-pair fine-tuning with AutoModelForSequenceClassification and truncation="only_first"
  so student answers (text_b) are preserved over long prompts/reference answers (text_a).
- Explicit truncation profiling and logging (never silent).
- Configurable class-weighted Cross-Entropy (none, inverse_freq, sqrt_inverse),
  weight decay, learning rate, batch size, gradient accumulation, and FP16 mixed precision.
- Per-epoch train/val loss history, accuracy, macro-F1, per-class metrics, confusion matrix,
  training time, and hardware logging.
- --smoke flag for fast CPU baseline verification.
- --eval_only flag for one-time final evaluation on the held-out test set.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

LABEL_LIST = ["FULL_CREDIT", "PARTIAL_CREDIT", "MISCONCEPTION", "NO_CREDIT"]
LABEL2ID = {lbl: i for i, lbl in enumerate(LABEL_LIST)}
ID2LABEL = {i: lbl for i, lbl in enumerate(LABEL_LIST)}

ML_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = ML_DIR / "dataset_audit" / "submission"
DEFAULT_SPLIT_FILE = ML_DIR / "data" / "train_val_split_seed42.json"
DEFAULT_OUTPUT_DIR = ML_DIR / "checkpoint"


def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass


def load_usable_records(paths: List[Path], target_split: str) -> List[Dict[str, Any]]:
    """Load canonical sequence-pair CSVs for a single evaluation_split ('train' or 'test')."""
    records: List[Dict[str, Any]] = []
    for p in paths:
        if not p.exists():
            raise FileNotFoundError(f"Canonical dataset file not found: {p}")
        with open(p, "r", encoding="utf-8", errors="strict") as f:
            for r in csv.DictReader(f):
                eval_split = r.get("evaluation_split", "").strip()
                if eval_split != target_split:
                    continue
                if r.get("is_usable_for_supervised_training", "").strip() != "True":
                    continue
                lbl = r.get("mapped_label", "").strip()
                if lbl not in LABEL2ID:
                    continue
                text_a = r.get("text_a", "").strip()
                text_b = r.get("text_b", "").strip()
                if not text_b:
                    continue
                records.append(
                    {
                        "record_id": r.get("record_id", ""),
                        "response_id": r.get("response_id", ""),
                        "dataset_source": r.get("dataset_source", ""),
                        "question_id": r.get("question_id", ""),
                        "criterion_id": r.get("criterion_id", ""),
                        "criterion": text_a,
                        "response": text_b,
                        "label": lbl,
                    }
                )
    return records


def load_train_val_split(
    data_dir: Path, split_file: Path
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Load usable training pool and partition into train/val using a deterministic split file."""
    if not split_file.exists():
        raise FileNotFoundError(
            f"Split file not found: {split_file}. Run create_val_split.py first."
        )
    train_pool = load_usable_records(
        [data_dir / "ricechem_train.csv", data_dir / "dsa_rubriceval.csv"],
        target_split="train",
    )
    with open(split_file, "r", encoding="utf-8") as f:
        split_obj = json.load(f)

    train_ids = set(split_obj["train_record_ids"])
    val_ids = set(split_obj["val_record_ids"])
    if train_ids & val_ids:
        raise ValueError("Overlap detected between train_record_ids and val_record_ids!")

    train_data = [r for r in train_pool if r["record_id"] in train_ids]
    val_data = [r for r in train_pool if r["record_id"] in val_ids]
    return train_data, val_data


def load_held_out_test(data_dir: Path) -> List[Dict[str, Any]]:
    """Load the held-out test set (evaluation_split == 'test') for final evaluation only."""
    return load_usable_records(
        [data_dir / "ricechem_test.csv", data_dir / "dsa_rubriceval.csv"],
        target_split="test",
    )


def compute_metrics(y_true: List[int], y_pred: List[int]) -> Dict[str, Any]:
    from sklearn.metrics import (
        accuracy_score,
        confusion_matrix,
        precision_recall_fscore_support,
    )

    acc = accuracy_score(y_true, y_pred)
    p_macro, r_macro, f1_macro, _ = precision_recall_fscore_support(
        y_true, y_pred, average="macro", zero_division=0
    )
    p_weight, r_weight, f1_weight, _ = precision_recall_fscore_support(
        y_true, y_pred, average="weighted", zero_division=0
    )
    p_per, r_per, f1_per, sup_per = precision_recall_fscore_support(
        y_true, y_pred, labels=[0, 1, 2, 3], zero_division=0
    )
    per_class = {
        lbl: {
            "precision": round(float(p_per[i]), 4),
            "recall": round(float(r_per[i]), 4),
            "f1": round(float(f1_per[i]), 4),
            "support": int(sup_per[i]),
        }
        for i, lbl in enumerate(LABEL_LIST)
    }
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1, 2, 3]).tolist()
    return {
        "accuracy": round(float(acc), 4),
        "macro_f1": round(float(f1_macro), 4),
        "macro_precision": round(float(p_macro), 4),
        "macro_recall": round(float(r_macro), 4),
        "weighted_f1": round(float(f1_weight), 4),
        "per_class": per_class,
        "confusion_matrix": cm,
    }


def run_baselines(
    train_data: List[Dict[str, Any]], val_data: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Compute Majority Class and TF-IDF + Logistic Regression baselines."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    y_train = [LABEL2ID[item["label"]] for item in train_data]
    y_val = [LABEL2ID[item["label"]] for item in val_data]
    train_counts = Counter(item["label"] for item in train_data)
    val_counts = Counter(item["label"] for item in val_data)

    print(f"\n--- Train Split Label Distribution (N = {len(train_data)}) ---")
    for lbl in LABEL_LIST:
        cnt = train_counts.get(lbl, 0)
        pct = (cnt / len(train_data) * 100) if train_data else 0.0
        print(f"  {lbl:15s}: {cnt:5d} ({pct:5.1f}%)")

    print(f"\n--- Validation Split Label Distribution (N = {len(val_data)}) ---")
    for lbl in LABEL_LIST:
        cnt = val_counts.get(lbl, 0)
        pct = (cnt / len(val_data) * 100) if val_data else 0.0
        print(f"  {lbl:15s}: {cnt:5d} ({pct:5.1f}%)")

    majority_label_id = Counter(y_train).most_common(1)[0][0]
    maj_pred = [majority_label_id] * len(y_val)
    maj_metrics = compute_metrics(y_val, maj_pred)
    maj_metrics["majority_label"] = ID2LABEL[majority_label_id]

    X_train_text = [f"{item['criterion']} </s> {item['response']}" for item in train_data]
    X_val_text = [f"{item['criterion']} </s> {item['response']}" for item in val_data]

    vectorizer = TfidfVectorizer(ngram_range=(1, 2), max_features=3000, sublinear_tf=True)
    X_train_vec = vectorizer.fit_transform(X_train_text)
    X_val_vec = vectorizer.transform(X_val_text)

    clf = LogisticRegression(class_weight="balanced", max_iter=300, random_state=42)
    clf.fit(X_train_vec, y_train)
    lr_pred = clf.predict(X_val_vec)
    lr_metrics = compute_metrics(y_val, lr_pred)

    print("\n--- Baseline Results on Validation Split ---")
    print(
        f"  Majority ({maj_metrics['majority_label']}): "
        f"Acc = {maj_metrics['accuracy']:.4f}, Macro-F1 = {maj_metrics['macro_f1']:.4f}"
    )
    print(
        f"  TF-IDF + LogReg: "
        f"Acc = {lr_metrics['accuracy']:.4f}, Macro-F1 = {lr_metrics['macro_f1']:.4f}"
    )

    return {
        "train_distribution": dict(train_counts),
        "val_distribution": dict(val_counts),
        "majority_baseline": maj_metrics,
        "tfidf_logreg_baseline": lr_metrics,
    }


def profile_and_encode_pairs(
    tokenizer: Any,
    records: List[Dict[str, Any]],
    max_length: int,
    split_name: str,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Tokenize sequence pairs with truncation='only_first' and compute truncation stats."""
    num_special = tokenizer.num_special_tokens_to_add(pair=True)
    budget = max_length - num_special

    n = len(records)
    pair_lens: List[int] = []
    resp_lens: List[int] = []
    text_a_truncated = 0
    text_b_truncated = 0
    encoded_items: List[Dict[str, Any]] = []

    for r in records:
        ids_a = tokenizer.encode(r["criterion"], add_special_tokens=False)
        ids_b = tokenizer.encode(r["response"], add_special_tokens=False)
        total_len = len(ids_a) + len(ids_b) + num_special
        pair_lens.append(total_len)
        resp_lens.append(len(ids_b))

        if len(ids_a) + len(ids_b) > budget:
            if len(ids_b) >= budget:
                # Student answer alone exceeds budget; trim both to fit max_length
                text_a_truncated += 1
                text_b_truncated += 1
            else:
                text_a_truncated += 1

        trunc_mode = "longest_first" if len(ids_b) > budget else "only_first"
        enc = tokenizer(
            r["criterion"],
            r["response"],
            truncation=trunc_mode,
            max_length=max_length,
            padding=False,
        )

        encoded_items.append(
            {
                "input_ids": enc["input_ids"],
                "attention_mask": enc["attention_mask"],
                "token_type_ids": enc.get("token_type_ids"),
                "labels": LABEL2ID[r["label"]],
                "record_id": r["record_id"],
                "dataset_source": r["dataset_source"],
            }
        )

    total_truncated = sum(1 for l in pair_lens if l > max_length)
    stats = {
        "split": split_name,
        "total_examples": n,
        "max_length": max_length,
        "truncation_strategy": "only_first",
        "median_pair_tokens": float(np.median(pair_lens)) if n else 0.0,
        "p95_pair_tokens": float(np.percentile(pair_lens, 95)) if n else 0.0,
        "max_pair_tokens": int(max(pair_lens)) if n else 0,
        "median_student_answer_tokens": float(np.median(resp_lens)) if n else 0.0,
        "max_student_answer_tokens": int(max(resp_lens)) if n else 0,
        "total_truncated_pairs": total_truncated,
        "total_truncated_pct": round((total_truncated / n * 100), 2) if n else 0.0,
        "text_a_truncated_count": text_a_truncated,
        "text_b_truncated_count": text_b_truncated,
        "text_b_truncated_pct": round((text_b_truncated / n * 100), 2) if n else 0.0,
    }
    print(
        f"[Truncation Profile - {split_name}] "
        f"N={n}, max_length={max_length}, truncated={total_truncated} ({stats['total_truncated_pct']}%), "
        f"text_a_trimmed={text_a_truncated}, student_answer_trimmed={text_b_truncated} ({stats['text_b_truncated_pct']}%)"
    )
    return encoded_items, stats


def make_collate_fn(tokenizer: Any):
    import torch

    def collate_fn(batch: List[Dict[str, Any]]) -> Dict[str, torch.Tensor]:
        features = []
        for item in batch:
            feat = {
                "input_ids": item["input_ids"],
                "attention_mask": item["attention_mask"],
            }
            if item.get("token_type_ids") is not None:
                feat["token_type_ids"] = item["token_type_ids"]
            features.append(feat)
        padded = tokenizer.pad(features, padding=True, return_tensors="pt")
        padded["labels"] = torch.tensor([item["labels"] for item in batch], dtype=torch.long)
        return padded

    return collate_fn


def compute_class_weights(train_data: List[Dict[str, Any]], mode: str) -> Optional[List[float]]:
    if mode == "none":
        return None
    y_train = [LABEL2ID[item["label"]] for item in train_data]
    counts = Counter(y_train)
    total = len(y_train)
    weights: List[float] = []
    for i in range(len(LABEL_LIST)):
        c = counts.get(i, 0)
        if c == 0:
            weights.append(1.0)
        elif mode == "inverse_freq":
            weights.append(total / (len(LABEL_LIST) * c))
        elif mode == "sqrt_inverse":
            weights.append(math.sqrt(total / (len(LABEL_LIST) * c)))
        else:
            raise ValueError(f"Unknown class_weights mode: {mode}")
    return weights


def run_smoke_training(args: argparse.Namespace) -> Dict[str, Any]:
    """Fast CPU verification mode checking split integrity and baseline metrics."""
    print("=== Running Smoke Baseline Verification (No Test Set Leakage) ===")
    train_data, val_data = load_train_val_split(Path(args.data_dir), Path(args.split_file))
    print(f"Loaded {len(train_data)} train examples, {len(val_data)} validation examples.")

    baselines = run_baselines(train_data, val_data)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "label_map.json", "w", encoding="utf-8") as f:
        json.dump({"id2label": ID2LABEL, "label2id": LABEL2ID}, f, indent=2)

    results = {
        "status": "READY_FOR_TRAINING",
        "mode": "smoke",
        "split_file": str(args.split_file),
        "dataset_summary": {
            "train_samples": len(train_data),
            "val_samples": len(val_data),
            "label_taxonomy": LABEL_LIST,
        },
        "baselines": baselines,
    }
    with open(out_dir / "baseline_metrics.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"\nSmoke verification complete. Saved to {out_dir / 'baseline_metrics.json'}")
    return results


def run_torch_training(args: argparse.Namespace) -> Dict[str, Any]:
    """Full PyTorch / HuggingFace Transformers fine-tuning loop."""
    import torch
    from torch.utils.data import DataLoader
    from transformers import (
        AutoModelForSequenceClassification,
        AutoTokenizer,
        get_linear_schedule_with_warmup,
    )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_fp16 = bool(args.fp16 and device.type == "cuda")
    gpu_name = torch.cuda.get_device_name(0) if device.type == "cuda" else "CPU"
    gpu_vram_gb = (
        round(torch.cuda.get_device_properties(0).total_memory / (1024**3), 2)
        if device.type == "cuda"
        else 0.0
    )

    print("\n=== Running Transformer Fine-Tuning Pipeline ===")
    print(f"Device: {device} ({gpu_name}, {gpu_vram_gb} GB VRAM) | FP16: {use_fp16}")
    print(f"Model: {args.model_name} | Seed: {args.seed}")

    train_data, val_data = load_train_val_split(Path(args.data_dir), Path(args.split_file))
    if args.max_train_samples > 0:
        train_data = train_data[: args.max_train_samples]
    if args.max_val_samples > 0:
        val_data = val_data[: args.max_val_samples]

    baselines = run_baselines(train_data, val_data)

    print(f"\nLoading tokenizer and model: {args.model_name}...")
    tokenizer = AutoTokenizer.from_pretrained(args.model_name)
    model = AutoModelForSequenceClassification.from_pretrained(
        args.model_name,
        num_labels=len(LABEL_LIST),
        id2label=ID2LABEL,
        label2id=LABEL2ID,
    ).float().to(device)
    print(f"Model parameter dtype: {next(model.parameters()).dtype}")

    train_encoded, train_trunc_stats = profile_and_encode_pairs(
        tokenizer, train_data, args.max_length, "train"
    )
    val_encoded, val_trunc_stats = profile_and_encode_pairs(
        tokenizer, val_data, args.max_length, "validation"
    )

    class_weights = compute_class_weights(train_data, args.class_weights)
    if class_weights is not None:
        weight_tensor = torch.tensor(class_weights, dtype=torch.float, device=device)
        loss_fn = torch.nn.CrossEntropyLoss(weight=weight_tensor)
        print(f"Loss: CrossEntropyLoss ({args.class_weights}) -> {dict(zip(LABEL_LIST, [round(w, 3) for w in class_weights]))}")
    else:
        loss_fn = torch.nn.CrossEntropyLoss()
        print("Loss: Unweighted CrossEntropyLoss")

    collate_fn = make_collate_fn(tokenizer)
    train_loader = DataLoader(
        train_encoded, batch_size=args.batch_size, shuffle=True, collate_fn=collate_fn
    )
    val_loader = DataLoader(
        val_encoded, batch_size=args.batch_size, shuffle=False, collate_fn=collate_fn
    )

    optimizer = torch.optim.AdamW(
        model.parameters(), lr=args.learning_rate, weight_decay=args.weight_decay
    )
    steps_per_epoch = max(1, math.ceil(len(train_loader) / args.grad_accum_steps))
    total_steps = steps_per_epoch * args.epochs
    warmup_steps = int(total_steps * args.warmup_ratio)
    scheduler = get_linear_schedule_with_warmup(
        optimizer, num_warmup_steps=warmup_steps, num_training_steps=total_steps
    )
    scaler = torch.amp.GradScaler("cuda", enabled=use_fp16)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    best_val_f1 = -1.0
    best_epoch = 0
    best_metrics: Dict[str, Any] = {}
    history: List[Dict[str, Any]] = []
    train_start = time.time()

    print(
        f"\nStarting fine-tuning: epochs={args.epochs}, batch_size={args.batch_size}, "
        f"grad_accum={args.grad_accum_steps}, lr={args.learning_rate}, weight_decay={args.weight_decay}"
    )

    for epoch in range(1, args.epochs + 1):
        ep_start = time.time()
        model.train()
        total_train_loss = 0.0
        optimizer.zero_grad()

        for step, batch in enumerate(train_loader, 1):
            labels = batch.pop("labels").to(device)
            input_batch = {k: v.to(device) for k, v in batch.items()}

            with torch.amp.autocast("cuda", enabled=use_fp16):
                logits = model(**input_batch).logits
                raw_loss = loss_fn(logits.float(), labels)
                loss = raw_loss / args.grad_accum_steps

            scaler.scale(loss).backward()
            total_train_loss += raw_loss.item()

            if step % args.grad_accum_steps == 0 or step == len(train_loader):
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
                scheduler.step()
                optimizer.zero_grad()

            if step % 200 == 0 or step == len(train_loader):
                print(
                    f"  Epoch {epoch}/{args.epochs} - Step {step}/{len(train_loader)} "
                    f"- Avg Loss: {total_train_loss / step:.4f}",
                    flush=True,
                )

        # Validation
        model.eval()
        total_val_loss = 0.0
        val_preds: List[int] = []
        val_targets: List[int] = []
        with torch.no_grad():
            for batch in val_loader:
                labels = batch.pop("labels").to(device)
                input_batch = {k: v.to(device) for k, v in batch.items()}
                with torch.amp.autocast("cuda", enabled=use_fp16):
                    logits = model(**input_batch).logits
                    v_loss = loss_fn(logits.float(), labels)
                total_val_loss += v_loss.item()
                val_preds.extend(torch.argmax(logits, dim=-1).cpu().tolist())
                val_targets.extend(labels.cpu().tolist())

        metrics = compute_metrics(val_targets, val_preds)
        avg_train_loss = round(total_train_loss / max(1, len(train_loader)), 4)
        avg_val_loss = round(total_val_loss / max(1, len(val_loader)), 4)
        ep_secs = round(time.time() - ep_start, 2)

        epoch_record = {
            "epoch": epoch,
            "train_loss": avg_train_loss,
            "val_loss": avg_val_loss,
            "val_accuracy": metrics["accuracy"],
            "val_macro_f1": metrics["macro_f1"],
            "val_weighted_f1": metrics["weighted_f1"],
            "epoch_seconds": ep_secs,
        }
        history.append(epoch_record)
        print(
            f"Epoch {epoch}/{args.epochs} ({ep_secs}s) - "
            f"Train Loss: {avg_train_loss:.4f} | Val Loss: {avg_val_loss:.4f} | "
            f"Val Acc: {metrics['accuracy']:.4f} | Val Macro-F1: {metrics['macro_f1']:.4f}"
        )

        if metrics["macro_f1"] > best_val_f1:
            best_val_f1 = metrics["macro_f1"]
            best_epoch = epoch
            best_metrics = metrics
            print(f"  -> New best Val Macro-F1: {best_val_f1:.4f}. Saving checkpoint to {out_dir}")
            model.save_pretrained(out_dir)
            tokenizer.save_pretrained(out_dir)

    total_seconds = round(time.time() - train_start, 2)

    with open(out_dir / "label_map.json", "w", encoding="utf-8") as f:
        json.dump({"id2label": ID2LABEL, "label2id": LABEL2ID}, f, indent=2)

    results = {
        "status": "TRAINING_COMPLETED",
        "config": {
            "model_name": args.model_name,
            "seed": args.seed,
            "epochs": args.epochs,
            "batch_size": args.batch_size,
            "grad_accum_steps": args.grad_accum_steps,
            "effective_batch_size": args.batch_size * args.grad_accum_steps,
            "learning_rate": args.learning_rate,
            "weight_decay": args.weight_decay,
            "warmup_ratio": args.warmup_ratio,
            "max_length": args.max_length,
            "class_weights": args.class_weights,
            "class_weight_values": [round(w, 4) for w in class_weights] if class_weights else None,
            "fp16": use_fp16,
            "split_file": str(args.split_file),
        },
        "hardware": {
            "device": str(device),
            "gpu_name": gpu_name,
            "gpu_vram_gb": gpu_vram_gb,
        },
        "timing": {
            "total_training_seconds": total_seconds,
        },
        "truncation_stats": {
            "train": train_trunc_stats,
            "validation": val_trunc_stats,
        },
        "best_epoch": best_epoch,
        "best_val_metrics": best_metrics,
        "history": history,
        "baselines": baselines,
    }
    with open(out_dir / "training_metrics.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"\nTraining complete in {total_seconds}s. Artifacts saved to {out_dir}")
    return results


def run_held_out_test_eval(args: argparse.Namespace) -> Dict[str, Any]:
    """One-time evaluation of the selected best checkpoint on the held-out test set."""
    import torch
    from torch.utils.data import DataLoader
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    ckpt_dir = Path(args.checkpoint_dir or args.output_dir)
    if not (ckpt_dir / "config.json").exists():
        raise FileNotFoundError(f"Checkpoint not found at {ckpt_dir}")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"\n=== Running Held-Out Test Evaluation ===")
    print(f"Checkpoint: {ckpt_dir} | Device: {device}")

    test_data = load_held_out_test(Path(args.data_dir))
    tokenizer = AutoTokenizer.from_pretrained(ckpt_dir)
    model = AutoModelForSequenceClassification.from_pretrained(ckpt_dir).float().to(device)
    model.eval()

    test_encoded, test_trunc_stats = profile_and_encode_pairs(
        tokenizer, test_data, args.max_length, "held_out_test"
    )
    collate_fn = make_collate_fn(tokenizer)
    test_loader = DataLoader(
        test_encoded, batch_size=args.batch_size, shuffle=False, collate_fn=collate_fn
    )

    preds: List[int] = []
    targets: List[int] = []
    probs_all: List[List[float]] = []

    with torch.no_grad():
        for batch in test_loader:
            labels = batch.pop("labels").tolist()
            input_batch = {k: v.to(device) for k, v in batch.items()}
            logits = model(**input_batch).logits
            probs = torch.softmax(logits, dim=-1).cpu().tolist()
            preds.extend(torch.argmax(logits, dim=-1).cpu().tolist())
            targets.extend(labels)
            probs_all.extend(probs)

    metrics = compute_metrics(targets, preds)
    results = {
        "status": "HELD_OUT_TEST_EVALUATED",
        "checkpoint_dir": str(ckpt_dir),
        "test_samples": len(test_data),
        "truncation_stats": test_trunc_stats,
        "test_metrics": metrics,
    }

    out_path = ckpt_dir / "test_metrics.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    if args.save_errors_csv:
        err_path = ckpt_dir / "test_errors.csv"
        with open(err_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "record_id",
                    "dataset_source",
                    "question_id",
                    "true_label",
                    "pred_label",
                    "pred_confidence",
                    "criterion",
                    "response",
                ],
            )
            writer.writeheader()
            for r, t_id, p_id, p_probs in zip(test_data, targets, preds, probs_all):
                if t_id != p_id:
                    writer.writerow(
                        {
                            "record_id": r["record_id"],
                            "dataset_source": r["dataset_source"],
                            "question_id": r["question_id"],
                            "true_label": ID2LABEL[t_id],
                            "pred_label": ID2LABEL[p_id],
                            "pred_confidence": round(max(p_probs), 4),
                            "criterion": r["criterion"][:300],
                            "response": r["response"][:500],
                        }
                    )
        print(f"Saved misclassified test examples to {err_path}")

    print(
        f"Test Acc: {metrics['accuracy']:.4f} | Test Macro-F1: {metrics['macro_f1']:.4f} | "
        f"Saved to {out_path}"
    )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AutoRubric Sequence-Pair Classifier Training & Evaluation Pipeline"
    )
    parser.add_argument("--data_dir", type=str, default=str(DEFAULT_DATA_DIR))
    parser.add_argument("--split_file", type=str, default=str(DEFAULT_SPLIT_FILE))
    parser.add_argument("--output_dir", type=str, default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--checkpoint_dir", type=str, default="")
    parser.add_argument("--model_name", type=str, default="microsoft/deberta-v3-base")
    parser.add_argument("--max_length", type=int, default=512)
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch_size", type=int, default=8)
    parser.add_argument("--grad_accum_steps", type=int, default=1)
    parser.add_argument("--learning_rate", type=float, default=2e-5)
    parser.add_argument("--weight_decay", type=float, default=0.01)
    parser.add_argument("--warmup_ratio", type=float, default=0.1)
    parser.add_argument(
        "--class_weights",
        type=str,
        choices=["inverse_freq", "sqrt_inverse", "none"],
        default="inverse_freq",
    )
    parser.add_argument("--fp16", action="store_true", help="Enable CUDA FP16 mixed precision")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--smoke", action="store_true", help="Run CPU baseline verification only")
    parser.add_argument("--eval_only", action="store_true", help="Evaluate checkpoint on held-out test set")
    parser.add_argument("--save_errors_csv", action="store_true", help="Save misclassified test rows")
    parser.add_argument("--max_train_samples", type=int, default=0)
    parser.add_argument("--max_val_samples", type=int, default=0)

    args = parser.parse_args()
    set_seed(args.seed)

    if args.smoke:
        run_smoke_training(args)
    elif args.eval_only:
        run_held_out_test_eval(args)
    else:
        run_torch_training(args)


if __name__ == "__main__":
    main()
