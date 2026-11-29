# AutoRubric — Submission Dataset Package

**Package Location:** `autorubric/ml/dataset_audit/submission/`  
**Date:** November 2026  
**Status:** Clean, Submission-Ready, Empirically Validated (100% Suite Pass)  
**Branch:** `feature/ml-dataset-audit`  
**Latest Verification Status:** See [FINAL_SUBMISSION_STATUS.md](file:///H:/AutoRubric/autorubric/ml/dataset_audit/submission/FINAL_SUBMISSION_STATUS.md)

---

## 1. Package Purpose & Intended Use

This package provides a standardized, leakage-resistant dataset collection for training and evaluating **AutoRubric's answer checker model**.

The intended inference contract takes:
$$\mathcal{X} = (\text{Question Prompt}, [\text{Reference Answer}], \text{Rubric Criterion}, \text{Student Answer})$$
and predicts an atomic criterion-level decision:
$$\mathcal{Y} \in \{\mathbf{FULL\_CREDIT}, \mathbf{PARTIAL\_CREDIT}, \mathbf{MISCONCEPTION}, \mathbf{NO\_CREDIT}\}$$

All records in this package are derived from genuine human-graded student responses with verified permissive open-source code licenses (MIT / CC BY 4.0). Raw original labels are fully preserved alongside justified AutoRubric mappings, with explicit usability flags ensuring unlabelled or empty records never enter model training.

---

## 2. Package Manifest & File Inventory

```
autorubric/ml/dataset_audit/submission/
├── README.md                          <- This document (overview, usage, file inventory)
├── FINAL_SUBMISSION_STATUS.md         <- Comprehensive readiness audit table & final verdict
├── dataset_manifest.csv               <- Machine-readable manifest of all package artifacts
├── label_mapping.md                   <- Detailed operational label mapping specification
├── LICENSES_AND_ATTRIBUTION.md        <- Legal evidence, licensing terms, and student IP boundaries
├── DATASET_LIMITATIONS.md             <- Empirical limitations, sample constraints, and risks
├── TOKEN_LENGTH_REPORT.md             <- Empirical RoBERTa Byte-Level BPE token length distributions
├── VALIDATION_REPORT.md               <- Full 23-check automated integrity validation report
├── validate_submission.py             <- Reproducible automated test suite script
├── analyze_token_lengths.py           <- Standalone RoBERTa tokenizer profiling script
├── ricechem_train.csv                 <- Primary training set: Leave-One-Question-Out (Q1, Q2, Q3)
├── ricechem_test.csv                  <- Primary test set: Held-out unseen question (Q4)
├── dsa_rubriceval.csv                 <- Secondary training/eval set: 12 DSA questions (grouped)
└── benchmarks/
    ├── medly_english_benchmark.csv    <- Independent benchmark: 240 typed GCSE English essays
    └── medly_maths_benchmark.csv      <- Independent benchmark: 240 handwritten GCSE Maths canvases
```

---

## 3. Verified Dataset Counts: Canonical Rows vs. Usable Supervised Pairs

To eliminate confusion between raw audit inventories, unlabelled benchmark splits, and actual supervised training rows, the counts are explicitly reconciled below:

```
========================================================================================================================
DATASET ARTIFACT            CANONICAL ROWS   UNLABELED S-GRADES   EMPTY RESPONSES   USABLE SUPERVISED PAIRS   UNIQUE RESPONSES
========================================================================================================================
RiceChem Train (Q1, Q2, Q3)     7,076              1,424                132                 5,520                   750
RiceChem Test (Q4)              1,800                360                  6                 1,434                   239
DSA-RubricEval Train (NQ1–9)      225                  0                  0                   225                    45
DSA-RubricEval Test (NQ10–12)      75                  0                  0                    75                    15
------------------------------------------------------------------------------------------------------------------------
COMBINED SUPERVISED TRAIN       7,301              1,424                132                 5,745                   795
COMBINED SUPERVISED TEST        1,875                360                  6                 1,509                   254
TOTAL SUPERVISED CORPUS         9,176              1,784                138                 7,254                 1,049
========================================================================================================================
Independent Benchmarks (Excluded from criterion classification training):
- Medly English Benchmark: 240 double-marked typed essays (GCSE holistic marks, mean 274.3 words)
- Medly Maths Benchmark:   240 double-marked handwritten canvases (GCSE holistic marks)
========================================================================================================================
```

### Explanation of Missing / Blank Source Annotations:
1. **Unlabeled Upstream Rows (1,424 Train, 360 Test):**
   - In the raw RiceChem repository (`nlpatunt/rice_chem`), the S-GRADES benchmark creators intentionally stripped all ground-truth labels from `test.csv` in every question folder (`Q1/`–`Q4/`) to create a competitive evaluation partition.
   - **Handling:** These rows are preserved in the canonical CSVs with `original_label=""` and `mapped_label="UNLABELED"`. They are flagged with `is_usable_for_supervised_training=False` and `exclusion_reason="unlabeled_upstream_benchmark"`. They are strictly excluded from supervised training.
2. **Empty Student Submissions (132 Train, 6 Test Labelled Rows):**
   - Exactly 24 student response instances across raw RiceChem were genuine blank submissions (student left the exam question completely blank, earning Score = 0 and `False` across all criteria).
   - **Handling:** Preserved verbatim in the canonical CSVs, but flagged with `is_usable_for_supervised_training=False` and `exclusion_reason="empty_student_response"` so NLP models do not train on empty strings.

---

## 4. Model Input Format & Sequence-Pair Schema

All canonical CSVs provide standard, pre-formatted sequence-pair columns ready for direct ingestion by HuggingFace `AutoModelForSequenceClassification`:

| Column Name | Type | Description |
| :--- | :--- | :--- |
| `record_id` | String | Unique identifier: `ricechem_{eval_split}_{q}_{source_split}_{resp:04d}_c{crit:02d}` |
| `dataset_source` | String | Source tag (`ricechem` or `dsa_rubriceval`) |
| `question_id` | String | Exam question identifier (`Q1`–`Q4` or `NQ001`–`NQ012`) |
| `response_id` | String | Stable student response entity ID (`ricechem_resp_{q}_{split}_{id}` or `dsa_resp_{qid}_{student}`) |
| `criterion_id` | String | Rubric item ID (`c01`–`c09` or `R1`–`R5`) |
| `criterion_name`| String | Human-readable criterion statement |
| `source_split` | String | Original author split (`train`, `validation`, `test`) |
| `evaluation_split` | String | AutoRubric Leave-One-Question-Out split (`train` or `test`) |
| `original_label` | String | Verbatim raw annotation (`True`/`False`/`""` or `1`–`4`) |
| `mapped_label` | String | AutoRubric 4-class label (`FULL_CREDIT`, `PARTIAL_CREDIT`, `MISCONCEPTION`, `NO_CREDIT`, `UNLABELED`) |
| `is_usable_for_supervised_training` | Boolean | Strict filter (`True` or `False`) |
| `exclusion_reason` | String | Reason if unusable (`none`, `unlabeled_upstream_benchmark`, `empty_student_response`) |
| `text_a` | String | Pre-formatted condition: `Question: {prompt} \| Rubric Criterion: {criterion_name}` (RiceChem) or `Question ID: {qid} \| Rubric: {rubric} \| Reference: {model_answer}` (DSA) |
| `text_b` | String | Evidence: verbatim `student_response` |

---

## 5. Token Length Distributions & Context Window Feasibility

Measured empirically using the official `roberta-base` Byte-Level BPE tokenizer via sequence-pair encoding `tok.encode(text_a, text_b)` (see [TOKEN_LENGTH_REPORT.md](file:///H:/AutoRubric/autorubric/ml/dataset_audit/submission/TOKEN_LENGTH_REPORT.md)):

* **RiceChem Train (`text_a + text_b`):** Median = 350.0 tokens, 95th Percentile = 489.0 tokens, Max = 770 tokens. Only 2.70% (191 / 7,076 rows) exceed 512 tokens.
* **RiceChem Test Q4 (`text_a + text_b`):** Median = 150.0 tokens, 95th Percentile = 206.0 tokens, Max = 295 tokens. **0.00% exceed 384 tokens (100% fit).**
* **DSA-RubricEval (`text_a + text_b`):** Student answer alone: Median = 103.5 tokens. Full pair with lengthy reference answer: Median = 768.0 tokens (75.00% > 512). *Recommendation: Truncate reference model answer background details if needed.*
* **Medly English Essays:** Student essay alone: Median = 290.0 tokens, Max = 1,581 tokens. 21.67% exceed 512 tokens. *Recommendation: Proposition extraction (`PropositionExtractor`) is required for long essays.*

---

## 6. Baselines & Training Readiness

The dataset loader and baseline evaluation were executed via `python autorubric/ml/train_classifier.py --smoke`.

On the held-out test set ($N = 1,509$ usable pairs from unseen RiceChem Q4 and DSA NQ010–NQ012):
* **Majority Class Baseline (`NO_CREDIT`):**
  - Accuracy: **0.1537** | Macro-F1: **0.0888**
* **TF-IDF + Balanced Logistic Regression Baseline:**
  - Accuracy: **0.8257** | Macro-F1: **0.5381** (Full Credit F1: 0.9037, Partial Credit F1: 0.6935)
* **Critical Baseline Interpretation:**
  - **Severe Degradation on `NO_CREDIT`:** F1 = **0.0169**, Recall = **0.0086** (only 2 of 232 negative instances detected; lexical overlap fails to detect conceptual omission).
  - **Zero Support for `MISCONCEPTION`:** Support = 0 in held-out test split (Macro-F1 0.5381 averages over only the three represented test classes).
  - **Conclusion:** The TF-IDF baseline is **NOT** strong across all classes, demonstrating that fine-tuning a deep transformer is mandatory for trustworthy evaluation.

---

## 7. How to Reproduce

Execute from repository root (`H:\AutoRubric`):

```bash
# 1. Regenerate submission package and canonical CSVs from raw data
python autorubric/ml/dataset_audit/create_submission_package.py

# 2. Run automated validation suite (29 checks, RFC 4180 parsing, field counts, leakage)
python autorubric/ml/dataset_audit/submission/validate_submission.py

# 3. Profile empirical token length distributions using official sequence-pair encoding
python autorubric/ml/dataset_audit/submission/analyze_token_lengths.py

# 4. Verify training data loader, class distributions, and baseline models
python autorubric/ml/train_classifier.py --smoke

# 5. Run a short sequence-pair transformer fine-tuning integration test
python autorubric/ml/train_classifier.py --epochs 1 --max_train_samples 16 --max_val_samples 8 --batch_size 4 --max_length 64
```
