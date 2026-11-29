# AutoRubric Dataset Package — Final Submission Readiness Status

**Repository:** `https://github.com/smriti-02/AutoRubric`  
**Branch:** `feature/ml-dataset-audit`  
**Package Location:** `autorubric/ml/dataset_audit/submission/`  
**Date:** November 2026  
**Auditor:** Senior ML Research Engineer & Dataset Engineer  
**Final Verdict:** **PACKAGE VERIFIED & READY FOR SUBMISSION AND MODEL TRAINING**

---

## 1. Executive Summary Table

| Check | Result | Evidence |
| :--- | :--- | :--- |
| **Dataset counts** | **PASS** | Canonical rows: RiceChem Train = 7,076; RiceChem Test = 1,800; DSA = 300 (225 train, 75 test); Medly English = 240; Medly Maths = 240. Usable supervised pairs: Combined Train = 5,745 (795 unique responses); Combined Test = 1,509 (254 unique responses). Total canonical = 9,176. |
| **Missing labels** | **PASS** | 1,424 train rows and 360 test rows in RiceChem originated from the S-GRADES competition `test.csv` where authors deliberately withheld ground-truth labels. These are preserved with `original_label=""`, mapped to `UNLABELED`, and strictly isolated with `is_usable_for_supervised_training=False`. Zero unlabeled rows enter training. |
| **Empty responses** | **PASS** | Exactly 24 student response instances across raw RiceChem (145 train rows, 12 test rows) are genuine empty student submissions (Score = 0). Preserved in canonical CSVs with `is_usable_for_supervised_training=False` and `exclusion_reason='empty_student_response'`. Zero empty strings enter model training. |
| **Train/test leakage** | **PASS** | Evaluated via Leave-One-Question-Out (LOQO). Zero student response overlap between train and test (`rc_resp_leakage = set()`, `dsa_leakage = set()`). Zero question overlap (RiceChem: Q1–Q3 train, Q4 test; DSA: NQ001–NQ009 train, NQ010–NQ012 test). |
| **DSA grouping** | **PASS** | Exactly 60 response instances (`dsa_resp_{QID}_{StudentID}`) with exactly 5 Bloom-aligned criteria each ($60 \times 5 = 300$). All 5 evaluations per response are strictly co-located in the same partition (45 responses in train, 15 in test). Zero split fragmentation. |
| **Label mapping** | **PASS** | Clear taxonomy mapping: RiceChem positive criteria (`FULL_CREDIT` / `NO_CREDIT`), partial criteria (`PARTIAL_CREDIT`), Q1 error flag (`MISCONCEPTION`), withheld labels (`UNLABELED`). DSA 1–4 ordinal mapped to `FULL_CREDIT` (3–4), `PARTIAL_CREDIT` (2), `NO_CREDIT` (1 provisional). Original annotations preserved untouched. |
| **Token length** | **PASS** | Measured empirically using Byte-Level BPE `roberta-base`. RiceChem Train sequence pairs: Median 354.0 tokens, 95th 493.0 tokens, 2.85% > 512 tokens. RiceChem Test: Median 154.0 tokens, Max 299 tokens (0% > 384). DSA student answers: Median 103.5 tokens. Long Medly essays (Median 290w, Max 1,581 tokens) require proposition extraction. |
| **Licensing** | **PASS** (Permissive Code/Data; Student IP Caveat documented) | Upstream repos licensed under MIT (RiceChem, DSA) and CC BY 4.0 (Medly). Clear legal boundary: code/schemas are permissive, but student exam text copyright requires standard institutional review for proprietary SaaS. All NC/SA/competition datasets strictly excluded. |
| **Reproducibility** | **PASS** | Standalone deterministic pipeline: `create_submission_package.py` regenerates all files; `validate_submission.py` executes 23 automated assertions (100% pass); `analyze_token_lengths.py` calculates empirical distributions; `train_classifier.py --smoke` runs baselines. |
| **Training readiness** | **READY** | Usable supervised pairs isolated (5,745 train, 1,509 test). Label distribution verified. Majority Class Baseline (Acc: 0.1537, Macro-F1: 0.0888) and TF-IDF + Balanced LogReg Baseline (Acc: 0.8257, Macro-F1: 0.5381) established. Ready for RoBERTa/DeBERTa fine-tuning. |

---

## 2. Reconciled Supervised vs. Audit Counts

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

---

## 3. Empirical Baselines on Usable Held-Out Test Set (N = 1,509)

*Evaluation Partition: Held-out unseen RiceChem Question 4 (1,434 pairs) + Held-out DSA Questions NQ010–NQ012 (75 pairs).*

| Baseline Model | Accuracy | Macro-F1 | Weighted-F1 | Full Credit F1 | Partial Credit F1 | No Credit F1 | Misconception F1 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Majority Class (`NO_CREDIT`)** | 0.1537 | 0.0888 | 0.0410 | 0.0000 | 0.0000 | 0.2665 | 0.0000 (support=0) |
| **TF-IDF + Balanced LogReg** | **0.8257** | **0.5381** | **0.7614** | **0.9037** | **0.6935** | **0.0169** | 0.0000 (support=0) |

*Note: In accordance with academic honesty, no transformer model weights are claimed trained until a full PyTorch fine-tuning execution run has completed.*

---

## 4. Commands to Reproduce Validation & Execution

From the repository root (`H:\AutoRubric`):

```bash
# 1. Regenerate submission package and canonical CSVs from raw data
python autorubric/ml/dataset_audit/create_submission_package.py

# 2. Run automated verification suite (23 checks, RFC 4180 parsing, leakage, labels)
python autorubric/ml/dataset_audit/submission/validate_submission.py

# 3. Measure empirical token length distributions with official RoBERTa tokenizer
python autorubric/ml/dataset_audit/submission/analyze_token_lengths.py

# 4. Verify training data loader, class distributions, and baseline models
python autorubric/ml/train_classifier.py --smoke
```
