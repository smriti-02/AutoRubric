"""Create a deterministic, grouped, stratified train/validation split from the canonical training data.

Ensures:
- Strictly uses only usable training rows (`evaluation_split == "train"`,
  `is_usable_for_supervised_training == "True"`, non-empty `text_b`).
- Never touches the held-out test set (`evaluation_split == "test"`).
- Groups by `response_id` so multiple criteria for the same student response
  never span across train and validation.
- Stratifies by `(dataset_source, question_id, has_misconception, has_partial)`
  so rare classes (`MISCONCEPTION`, `PARTIAL_CREDIT`) and both datasets are
  represented in both train and validation splits.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List


ML_DIR = Path(__file__).resolve().parent
SUBMISSION_DIR = ML_DIR / "dataset_audit" / "submission"
DEFAULT_OUTPUT = ML_DIR / "data" / "train_val_split_seed42.json"


def load_usable_train_rows(data_dir: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for fname in ("ricechem_train.csv", "dsa_rubriceval.csv"):
        path = data_dir / fname
        if not path.exists():
            raise FileNotFoundError(f"Expected canonical dataset file not found: {path}")
        with open(path, "r", encoding="utf-8", errors="strict") as f:
            for r in csv.DictReader(f):
                if r.get("evaluation_split", "").strip() != "train":
                    continue
                if r.get("is_usable_for_supervised_training", "").strip() != "True":
                    continue
                if not r.get("text_b", "").strip():
                    continue
                if not r.get("mapped_label", "").strip():
                    continue
                rows.append(r)
    return rows


def build_grouped_split(
    rows: List[Dict[str, Any]], val_ratio: float = 0.15, seed: int = 42
) -> Dict[str, Any]:
    rng = random.Random(seed)

    by_resp: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_resp[r["response_id"]].append(r)

    # Stratify response groups by (dataset_source, question_id, has_misconception, has_partial)
    strata: Dict[tuple, List[str]] = defaultdict(list)
    for resp_id, group in by_resp.items():
        labels = {g["mapped_label"] for g in group}
        key = (
            group[0]["dataset_source"],
            group[0]["question_id"],
            "MISCONCEPTION" in labels,
            "PARTIAL_CREDIT" in labels,
        )
        strata[key].append(resp_id)

    train_resp_ids: List[str] = []
    val_resp_ids: List[str] = []

    for key in sorted(strata.keys()):
        resp_ids = sorted(strata[key])
        rng.shuffle(resp_ids)
        n = len(resp_ids)
        if n <= 1:
            train_resp_ids.extend(resp_ids)
            continue
        n_val = max(1, round(n * val_ratio))
        if n_val >= n:
            n_val = n - 1
        val_resp_ids.extend(resp_ids[:n_val])
        train_resp_ids.extend(resp_ids[n_val:])

    val_resp_set = set(val_resp_ids)
    train_resp_set = set(train_resp_ids)
    assert not (val_resp_set & train_resp_set), "Response leakage between train and val!"

    train_rows = [r for r in rows if r["response_id"] in train_resp_set]
    val_rows = [r for r in rows if r["response_id"] in val_resp_set]

    return {
        "seed": seed,
        "val_ratio_target": val_ratio,
        "grouping_key": "response_id",
        "stratification_keys": [
            "dataset_source",
            "question_id",
            "has_misconception",
            "has_partial",
        ],
        "summary": {
            "total_usable_train_pool": len(rows),
            "train_examples": len(train_rows),
            "val_examples": len(val_rows),
            "train_responses": len(train_resp_set),
            "val_responses": len(val_resp_set),
            "train_label_distribution": dict(Counter(r["mapped_label"] for r in train_rows)),
            "val_label_distribution": dict(Counter(r["mapped_label"] for r in val_rows)),
            "train_source_distribution": dict(Counter(r["dataset_source"] for r in train_rows)),
            "val_source_distribution": dict(Counter(r["dataset_source"] for r in val_rows)),
        },
        "train_response_ids": sorted(train_resp_set),
        "val_response_ids": sorted(val_resp_set),
        "train_record_ids": [r["record_id"] for r in train_rows],
        "val_record_ids": [r["record_id"] for r in val_rows],
    }


def main():
    parser = argparse.ArgumentParser(description="Generate deterministic train/val split for AutoRubric")
    parser.add_argument("--data_dir", type=Path, default=SUBMISSION_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--val_ratio", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rows = load_usable_train_rows(args.data_dir)
    split = build_grouped_split(rows, val_ratio=args.val_ratio, seed=args.seed)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(split, f, indent=2)

    print(f"Saved split to {args.output}")
    print(json.dumps(split["summary"], indent=2))


if __name__ == "__main__":
    main()
