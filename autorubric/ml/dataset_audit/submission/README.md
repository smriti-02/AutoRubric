# AutoRubric — Submission Dataset Package

**Package Location:** `autorubric/ml/dataset_audit/submission/`  
**Date:** November 2026  
**Status:** Clean, Submission-Ready, Empirically Validated (100% Pass)  
**Branch:** `feature/ml-dataset-audit`  

---

## 1. Package Purpose & Intended Use

This package provides a standardized, leakage-resistant dataset collection for training and evaluating **AutoRubric's answer checker model**.

The intended inference contract takes:
$$\mathcal{X} = (\text{Question Prompt}, [\text{Reference Answer}], \text{Rubric Criterion}, \text{Student Answer})$$
and predicts a criterion-level decision:
$$\mathcal{Y} \in \{\mathbf{FULL\_CREDIT}, \mathbf{PARTIAL\_CREDIT}, \mathbf{MISCONCEPTION}, \mathbf{NO\_CREDIT}\}$$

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
├── VALIDATION_REPORT.md               <- RFC 4180 parsing and integrity validation report
├── validate_submission.py             <- Reusable multiline CSV integrity validation script
├── ricechem_train.csv                 <- Primary training set: Leave-One-Question-Out (Q1, Q2, Q3)
├── ricechem_test.csv                  <- Primary test set: Held-out unseen question (Q4)
├── dsa_rubriceval.csv                 <- Secondary training/eval set: 12 DSA questions (grouped)
└── benchmarks/
    ├── medly_english_benchmark.csv    <- Independent benchmark: 240 typed GCSE English essays
    └── medly_maths_benchmark.csv      <- Independent benchmark: 240 handwritten GCSE Maths canvases
```

### Exact Record Counts & File Specifications:

| File Name | Role | Student Responses | Data Rows / Pairs | Unique Questions | Original Labels | AutoRubric Mapped Labels | License |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`ricechem_train.csv`** | Primary Training | 964 responses (Q1–Q3) | **7,076 rows** | 3 (Q1, Q2, Q3) | Boolean (`True`/`False`) | `FULL_CREDIT`, `PARTIAL_CREDIT`, `MISCONCEPTION`, `NO_CREDIT` | Verified Permissive (MIT) |
| **`ricechem_test.csv`** | Primary Test | 300 responses (Q4) | **1,800 rows** | 1 (Q4 - Unseen) | Boolean (`True`/`False`) | `FULL_CREDIT`, `NO_CREDIT` | Verified Permissive (MIT) |
| **`dsa_rubriceval.csv`** | Secondary Training | 60 responses (59 unique)| **300 rows** | 12 (Bloom Levels) | Ordinal (1 to 4) | `FULL_CREDIT` (3-4), `PARTIAL_CREDIT` (2), `NO_CREDIT` (1 - prov.) | Verified Permissive (MIT) |
| **`benchmarks/medly_english_benchmark.csv`** | Independent Benchmark | 240 typed essays | **240 rows** | 6 GCSE English | Examiner marks (0–8/12/16)| Preserved raw marks (Holistic bands) | Attribution Required (CC BY 4.0) |
| **`benchmarks/medly_maths_benchmark.csv`** | Independent Benchmark | 240 canvas sheets | **240 rows** | 6 GCSE Maths | Examiner marks (0–8/12/16)| Preserved raw marks (Multimodal PNG) | Attribution Required (CC BY 4.0) |
| **`dataset_manifest.csv`** | Manifest Index | N/A | **5 data rows** | N/A | Metadata fields | Manifest summary | N/A |

---

## 3. Verified Training and Evaluation Arithmetic

To eliminate conflicting draft counts, the arithmetic is verified across all files:

```
========================================================================================
DATASET ARTIFACT                      STUDENT RESPONSES    CRITERION-LEVEL PAIRS / ROWS
========================================================================================
RiceChem Train (Q1, Q2, Q3)             964 responses       7,076 rows
RiceChem Test (Q4)                      300 responses       1,800 rows
RiceChem Total Subtotal               1,264 responses       8,876 rows
----------------------------------------------------------------------------------------
DSA-RubricEval Train (NQ001–NQ009)       45 responses         225 rows
DSA-RubricEval Test (NQ010–NQ012)        15 responses          75 rows
DSA-RubricEval Total Subtotal            60 responses         300 rows
----------------------------------------------------------------------------------------
COMBINED CRITERION TRAINING SET       1,009 responses       7,301 rows
COMBINED CRITERION TEST SET             315 responses       1,875 rows
TOTAL COMBINED CANONICAL PAIRS        1,324 responses       9,176 rows
========================================================================================
```

*(Note: Domain-specific test metrics must be evaluated and reported separately: Chemistry test on RiceChem Q4 [1,800 pairs]; Computer Science test on DSA-RubricEval test [75 pairs]; English essay holistic benchmark on Medly [240 essays]).*

---

## 4. Key Architectural & Provenance Specifications

### 1. RiceChem Split Provenance:
- In the raw RiceChem repository, each question folder (`Q1/`, `Q2/`, `Q3/`, `Q4/`) contained its own internal `train.csv`, `validation.csv`, and `test.csv` splits created by the original authors.
- To prevent confusion while retaining complete upstream provenance:
  - `source_split`: Preserves the upstream author partition (`train`, `validation`, `test`).
  - `evaluation_split`: Designates the Leave-One-Question-Out partition. All Q1–Q3 rows are explicitly labeled `train`; all Q4 rows are explicitly labeled `test`.
  - `record_id`: Formatted as `ricechem_{evaluation_split}_{question_id}_{source_split}_{resp_idx}_c{crit_idx}` (e.g. `ricechem_test_Q4_train_0001_c01`), completely eliminating ambiguous cross-split identifiers.

### 2. Available Model Input Fields by Dataset:
AutoRubric enforces that **no reference answers are fabricated**:
- **RiceChem:**
  - `prompt`: Available (scientific context, sub-questions, data).
  - `reference_answer`: **NOT AVAILABLE** in raw dataset. The prompt and explicit rubric criteria define target knowledge; no reference answer string exists in the raw CSV.
  - `criterion_name`: Available (27 conceptual criteria).
  - `student_response`: Available (verbatim chemistry explanation).
  - *Inference Form:* $\langle \text{Prompt}, \text{Rubric Criterion}, \text{Student Response} \rangle \longrightarrow \text{Label}$.
- **DSA-RubricEval:**
  - `question_id`: Available (`NQ001` to `NQ012`).
  - `model_answer`: **AVAILABLE** (expert reference solution present in raw CSV).
  - `rubric_name` / `rubric_id`: Available (5 Bloom-aligned dimensions).
  - `response_text`: Available (verbatim algorithm explanation).
  - `bloom_level`: Available (`Remember` to `Create`).
  - *Inference Form:* $\langle \text{Model Answer}, \text{Rubric Dimension}, \text{Student Response} \rangle \longrightarrow \text{Score/Label}$.
- **Medly Marking Benchmark:**
  - `question_text`: Available (literary extract + question prompt).
  - `markscheme`: Available (official UK GCSE multi-band descriptors and indicative content).
  - `student_essay_text` / `canvas_image_path`: Available.
  - `reference_answer`: Multi-band rubric descriptors rather than a single verbatim text string.

### 3. DSA-RubricEval Leakage Prevention & Response Grouping:
- **Stable Response Identity:** Established as `response_id = dsa_resp_{QID}_{StudentID}` across all 60 student response instances.
- **Strict Response Grouping:** All 5 rubric evaluations for a given response entity are strictly co-located in the same partition. Zero responses are split across train and test.
- **Question-Disjoint Property:** Questions `NQ001`–`NQ009` are assigned to train (45 responses, 225 rows); questions `NQ010`–`NQ012` are assigned to test (15 responses, 75 rows). Zero question overlap.

### 4. Independent Benchmark Usage (Medly Marking Benchmark):
- **Strict Isolation:** Medly is kept in `benchmarks/` and must **never** be mixed into criterion-level training data.
- **Evaluation Role:** Medly provides double-marked human examiner scores across 4 mark scheme bands. Because it does not contain sentence-level binary criterion flags, it **cannot directly validate criterion-level classification accuracy (Precision/Recall/F1)**.
- **Appropriate Metrics:** Used exclusively to benchmark the correlation of AutoRubric's aggregated total scores against professional human examiners via:
  - Quadratic Weighted Kappa (QWK)
  - Pearson correlation ($r$)
  - Spearman rank correlation ($\rho$)
  - Mean Absolute Error (MAE)

### 5. Licensing & Upstream Rights Nuance:
- Upstream open-source licenses:
  - RiceChem repository code and data packaging: **MIT License**.
  - DSA-RubricEval repository: **MIT License**.
  - Medly Marking Benchmark repository: **CC BY 4.0**.
- **Important IP Notice:** While the repository frameworks are licensed under MIT and CC BY 4.0, student-submitted exam texts originate from institutional classroom assessments. Anonymization (FERPA/GDPR) has been verified. Commercial production deployment should undergo standard institutional IP review.

---

## 6. RFC 4180 Parsing & Validation

All CSVs in this package were parsed and validated using [validate_submission.py](file:///H:/AutoRubric/autorubric/ml/dataset_audit/submission/validate_submission.py). Full validation output is recorded in [VALIDATION_REPORT.md](file:///H:/AutoRubric/autorubric/ml/dataset_audit/submission/VALIDATION_REPORT.md):
- **Multiline Parsing:** 100% PASS (multiline quoted student essays parse cleanly without delimiter corruption).
- **Row Counts:** 100% PASS (RiceChem train: 7,076; RiceChem test: 1,800; DSA: 300; Medly English: 240; Medly Maths: 240).
- **ID Uniqueness:** 100% PASS (All IDs across all files are strictly unique).
- **Zero Leakage:** 100% PASS (All 60 DSA responses strictly co-located; zero question overlap).
