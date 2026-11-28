"""
AutoRubric — Dataset Inspection and Audit Script
Reusable tool for inspecting, profiling, and quality-checking educational grading datasets.
"""

import os
import sys
import json
import csv
import re
import argparse
from collections import Counter, defaultdict
import numpy as np

try:
    import pyarrow.parquet as pq
except ImportError:
    pq = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE_DIR, "raw_data")
AUDIT_DIR = os.path.join(BASE_DIR, "audit_results")

def count_words(text):
    if not text:
        return 0
    return len(re.findall(r"\b\w+\b", str(text)))

def calc_stats(lengths):
    if not lengths:
        return {}
    arr = np.array(lengths)
    n = len(arr)
    return {
        "count": int(n),
        "mean_words": round(float(np.mean(arr)), 2),
        "median_words": round(float(np.median(arr)), 2),
        "min_words": int(np.min(arr)),
        "max_words": int(np.max(arr)),
        "p25": round(float(np.percentile(arr, 25)), 2),
        "p75": round(float(np.percentile(arr, 75)), 2),
        "pct_below_20": round(float(np.sum(arr < 20) / n * 100), 2),
        "pct_20_to_100": round(float(np.sum((arr >= 20) & (arr <= 100)) / n * 100), 2),
        "pct_100_to_250": round(float(np.sum((arr > 100) & (arr <= 250)) / n * 100), 2),
        "pct_above_250": round(float(np.sum(arr > 250) / n * 100), 2),
    }

def inspect_dataset(name):
    summary_file = os.path.join(AUDIT_DIR, "all_audits_summary.json")
    if not os.path.exists(summary_file):
        print(f"Audit summary not found at {summary_file}. Run run_dataset_audit.py first.")
        return
    with open(summary_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    if name not in data:
        print(f"Dataset '{name}' not found. Available: {list(data.keys())}")
        return
    info = data[name]
    print(f"\n=======================================================")
    print(f" DATASET: {info.get('dataset_name', name)}")
    print(f" Domain: {info.get('domain')} | Level: {info.get('educational_level')}")
    print(f"=======================================================")
    print(json.dumps(info, indent=2))

def main():
    parser = argparse.ArgumentParser(description="AutoRubric Dataset Inspector")
    parser.add_argument("--dataset", type=str, default="all", help="Dataset key or 'all'")
    args = parser.parse_args()

    summary_file = os.path.join(AUDIT_DIR, "all_audits_summary.json")
    if not os.path.exists(summary_file):
        print("Running run_dataset_audit.py first...")
        import run_dataset_audit
        run_dataset_audit.main()

    with open(summary_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    if args.dataset == "all":
        print(f"\n{'Dataset Name':36} | {'Total N':8} | {'Mean Words':10} | {'<20 Words':10} | {'>250 Words':10}")
        print("-" * 85)
        for k, v in data.items():
            name = v.get("dataset_name", k)
            n = v.get("total_records") or v.get("total_train_records") or v.get("total_records_analyzed") or v.get("total_open_ended_records")
            lens = v.get("length_stats") or v.get("english_essay_length_stats") or v.get("answer_length_stats")
            mean_w = lens.get("mean_words") or lens.get("mean", "N/A")
            p_low = lens.get("pct_below_20", "N/A")
            p_high = lens.get("pct_above_250", "N/A")
            print(f"{name:36} | {str(n):8} | {str(mean_w):10} | {str(p_low)+'%':10} | {str(p_high)+'%':10}")
    else:
        inspect_dataset(args.dataset)

if __name__ == "__main__":
    main()
