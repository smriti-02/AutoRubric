# AutoRubric — Submission Dataset Package

**Package Location:** `autorubric/ml/dataset_audit/submission/`  
**Date:** November 2026  
**Status:** Clean, Submission-Ready, Empirically Verified  
**Branch:** `feature/ml-dataset-audit`  

---

## 1. Package Purpose & Intended Use

This package provides a standardized, leakage-resistant dataset collection for training and evaluating **AutoRubric's answer checker model**.

The intended inference contract takes:
$$\mathcal{X} = (\text{Question}, \text{Reference Answer}, \text{Rubric Criterion}, \text{Student Answer})$$
and predicts a criterion-level decision $\mathcal{Y} \in \{\mathbf{FULL\_CREDIT}, \mathbf{PARTIAL\_CREDIT}, \mathbf{MISCONCEPTION}, \mathbf{NO\_CREDIT}\}$.

All records in this package are derived from genuine human-graded student responses with verified permissive or attribution licenses. Raw original labels are fully preserved alongside justified AutoRubric mappings.

---

## 2. Package Manifest & File Inventory

```
autorubric/ml/dataset_audit/submission/
├── README.md                          <- This document (overview, usage, file inventory)
├── dataset_manifest.csv               <- Machine-readable manifest of all package artifacts
├── label_mapping.md                   <- Detailed operational label mapping specification
├── LICENSES_AND_ATTRIBUTION.md        <- Legal evidence, licensing terms, and formal attribution
├── DATASET_LIMITATIONS.md             <- Empirical limitations, sample constraints, and risks
├── ricechem_train.csv                 <- Primary training set: Leave-One-Question-Out (Q1, Q2, Q3)
├── ricechem_test.csv                  <- Primary test set: Held-out unseen question (Q4)
├── dsa_rubriceval.csv                 <- Secondary training/eval set: 12 DSA questions (grouped)
└── benchmarks/
    ├── medly_english_benchmark.csv    <- Independent benchmark: 240 typed GCSE English essays
    └── medly_maths_benchmark.csv      <- Independent benchmark: 240 handwritten GCSE Maths canvases
```

### Exact Record Counts & File Specifications:

| File Name | Domain | Student Responses | Criterion Rows | Split / Status | License |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`ricechem_train.csv`** | College Chemistry | 964 responses (Q1–Q3) | **7,076 rows** | Train (LOQO) | Verified Permissive (MIT) |
| **`ricechem_test.csv`** | College Chemistry | 300 responses (Q4) | **1,800 rows** | Test (Unseen Question) | Verified Permissive (MIT) |
| **`dsa_rubriceval.csv`** | College CS / DSA | 60 responses (59 unique)| **300 rows** | 225 Train, 75 Test | Verified Permissive (MIT) |
| **`benchmarks/medly_english_benchmark.csv`** | GCSE English Literature | 240 typed essays | **240 essays** | Independent Test | Attribution Required (CC BY 4.0) |
| **`benchmarks/medly_maths_benchmark.csv`** | GCSE Mathematics | 240 canvas sheets | **240 canvases** | Multimodal Benchmark | Attribution Required (CC BY 4.0) |

---

## 3. Resolution of the 228-Pair Discrepancy

During the initial audit pass, a mathematical discrepancy appeared between the reported **8,876 total criterion pairs** and an **8,648 train/test split sum** ($8,876 - 8,648 = 228$).

### Empirical Resolution:
1. **Actual Raw Data Row Counts:**
   - Question 1: 328 responses $\times$ 9 conceptual criteria = **2,952 pairs**.
   - Question 2: 328 responses $\times$ 6 conceptual criteria = **1,968 pairs**.
   - Question 3: 308 responses $\times$ 7 conceptual criteria = **2,156 pairs**.
   - Question 4: 300 responses $\times$ 6 conceptual criteria = **1,800 pairs**.
   - **Total Conceptual Pairs across Q1–Q4:** $2,952 + 1,968 + 2,156 + 1,800 = \mathbf{8,876 \text{ pairs}}$.
2. **Origin of the Error:**
   - In earlier draft text, the Q1–Q3 training partition was mistakenly written as `6,848` instead of `7,076` ($2,952 + 1,968 + 2,156 = 7,076$).
   - Summing the erroneous `6,848` + `1,800` (Q4) produced `8,648`, creating an apparent deficit of exactly **228 pairs** ($7,076 - 6,848 = 228$).
3. **Verified Canonical Partition:**
   $$\mathbf{7,076} \text{ (Train in \texttt{ricechem\_train.csv})} + \mathbf{1,800} \text{ (Test in \texttt{ricechem\_test.csv})} = \mathbf{8,876 \text{ Total Rows}}$$
   Zero records were omitted. Both files match the exact raw data down to the individual row.

---

## 4. Key Dataset Descriptions

### 1. Primary Training: RiceChem
- **Source:** Hugging Face `nlpatunt/D_Rice_Chem` / ArXiv 2404.14316 / Rice University (Sonkar et al., AIED 2024).
- **Domain:** Undergraduate General Chemistry (Ionization energy, core charge, Bohr model, valence bond theory).
- **Structure:** 1,264 student responses with an average length of **124.8 words** (max 386 words). Evaluated against 27 distinct conceptual criteria by chemistry professors.
- **Unique Feature:** RiceChem is the **only public corpus with explicit, human-labeled misconception flags** (e.g. `Core charge calculation error = True`).
- **Partition:** `ricechem_train.csv` contains all responses for Q1, Q2, and Q3 (964 responses, 7,076 pairs). `ricechem_test.csv` contains all responses for Q4 (300 responses, 1,800 pairs), providing a strict test of question-generalization.

### 2. Secondary Training: DSA-RubricEval
- **Source:** GitHub `javedkhansheikh-ship-it/DSA-RubricEval` (Sheikh et al., 2025/2026).
- **Domain:** Undergraduate Computer Science (Data Structures & Algorithms: Linked Lists, Stacks, Trees, Time/Space Complexity).
- **Structure:** 12 questions spanning Bloom's revised taxonomy (Remember to Create). Contains 60 student response instances (59 unique texts from 5 students) evaluated across 5 rubric dimensions (Explanation, Comparison, Terminology, Logical Flow, Use Case) yielding 300 evaluations.
- **Original Scores:** Ordinal scale 1–4 from 5 independent evaluators. Score 4 & 3 $\rightarrow$ `FULL_CREDIT`, Score 2 $\rightarrow$ `PARTIAL_CREDIT`, Score 1 $\rightarrow$ `NO_CREDIT` (provisional).
- **Partition:** 9 questions (`NQ001`–`NQ009`) in train (225 rows); 3 questions (`NQ010`–`NQ012`) in test (75 rows). All evaluations for a given response are grouped together.

### 3. Independent Benchmarks: Medly Marking Benchmark
- **Source:** GitHub `medlyai/medly-marking-benchmark` (Fox et al., 2026 / Medly AI).
- **Role:** Held-out independent test benchmark for evaluating end-to-end long-answer grading against professional human examiners.
- **Structure:**
  - `medly_english_benchmark.csv`: 240 typed GCSE English essays (mean: **274.3 words**, max: 1,333 words) double-marked by 2 senior UK examiners against official exam board mark schemes.
  - `medly_maths_benchmark.csv`: 240 handwritten GCSE Maths canvas sheets (PNG images).

---

## 5. Recommended First Training Experiment

```
+----------------------------------------------------------------------------------------------------+
|                               RECOMMENDED FIRST EXPERIMENTAL PIPELINE                              |
+----------------------------------------------------------------------------------------------------+
|  1. TEXT PREPROCESSING & PROPOSITION EXTRACTION:                                                   |
|     - Run AutoRubric's existing `PropositionExtractor` (spaCy) on the student response.            |
|     - Generate a list of atomic factual propositions.                                              |
|                                                                                                    |
|  2. EVIDENCE RETRIEVAL (BI-ENCODER):                                                               |
|     - Compute dense similarity between the `criterion_name` and each extracted proposition using    |
|       `sentence-transformers/all-MiniLM-L6-v2`.                                                     |
|     - Retrieve top-k (k=2) most relevant student propositions.                                     |
|                                                                                                    |
|  3. FINE-GRAINED CROSS-ENCODER CLASSIFICATION:                                                     |
|     - Concatenate: `[CLS] criterion_name + prompt [SEP] top_2_propositions [SEP]` (<=250 tokens).   |
|     - Backbone: `microsoft/deberta-v3-base`.                                                       |
|     - Head: 4-class Softmax (`FULL_CREDIT`, `PARTIAL_CREDIT`, `MISCONCEPTION`, `NO_CREDIT`).       |
|                                                                                                    |
|  4. PARTITION & EVALUATION:                                                                        |
|     - Train on `ricechem_train.csv` + DSA train split (7,301 total training pairs).                |
|     - Evaluate on `ricechem_test.csv` (1,800 pairs) and zero-shot on Medly English essays.          |
+----------------------------------------------------------------------------------------------------+
```

All raw source datasets in `autorubric/ml/dataset_audit/raw_data/` remain untouched.
