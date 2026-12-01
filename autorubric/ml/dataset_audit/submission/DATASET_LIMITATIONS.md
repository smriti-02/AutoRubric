# AutoRubric Dataset Package — Empirical Limitations & Risk Analysis

**Package Location:** `autorubric/ml/dataset_audit/submission/`  
**Date:** November 2026  
**Auditor:** Senior ML Research Engineer & Dataset Engineer  

---

## 1. Executive Summary

This package provides verified, leakage-resistant data for training and evaluating automated student answer evaluation models. In accordance with honest engineering and scientific rigor, this document details the known limitations, sample constraints, domain coverage gaps, and potential failure modes of the included datasets.

---

## 2. Dataset-Specific Empirical Limitations

---

### 2.1 RiceChem (Primary Training Dataset)

1. **No Explicit Reference-Answer Field (Prompt & Criteria Only):**
   - The raw RiceChem dataset **does not contain a reference answer column**. It provides only the exam `Prompt`, the student's response (`student_response`), and binary flags for specific `criterion_name` rubrics.
   - *Strict Rule:* We do **not fabricate** synthetic reference answers. The model input schema for RiceChem is strictly:
     $$\langle \text{Prompt}, \text{Rubric Criterion}, \text{Student Response} \rangle \longrightarrow \text{Credit Label}$$
   - *Limitation:* Models trained on RiceChem learn to verify whether a student response satisfies an individual rubric criterion given a prompt, but do not learn direct reference-answer comparative alignment.
2. **Severe Question Diversity Bottleneck (N=4 Questions):**
   - RiceChem contains **1,264 student responses**, but they are distributed across **only 4 unique chemistry exam questions** (`Q1`, `Q2`, `Q3`, `Q4`).
   - *Risk:* A model trained on a random student split easily memorizes question-specific keywords (e.g. "silicon", "Coulomb", "hybridization") rather than learning general scientific reasoning.
   - *Mitigation:* We enforced Leave-One-Question-Out (LOQO) partitioning (`ricechem_train.csv` has Q1–Q3; `ricechem_test.csv` has Q4). However, evaluating on only 1 held-out question (Q4, 300 responses, 1,800 pairs) introduces higher statistical variance.
3. **Narrow Subject Domain:**
   - Content is restricted to undergraduate introductory general chemistry (Coulomb's Law, ionization energy, Bohr model, valence bond hybridization). It provides no direct supervision for physics mechanics, organic synthesis, or humanities.
4. **Imbalanced Misconception Coverage:**
   - While RiceChem is the only public corpus with explicit misconception flags, only Q1 contains a dedicated named misconception column (`Core charge calculation error`). Misconception supervision is absent in Q2, Q3, and Q4.
5. **Withheld Benchmark Labels in Upstream `test.csv` (1,784 Pairs):**
   - The S-GRADES benchmark release deliberately removed ground-truth labels from `test.csv` across all questions (Q1: 594, Q2: 396, Q3: 434, Q4: 360 rows).
   - *Strict Rule:* These are preserved with `original_label=""` and mapped to `UNLABELED`. They are flagged with `is_usable_for_supervised_training=False` and excluded from supervised loss computation.
6. **Empty Student Responses (138 Pairs Across 24 Responses):**
   - Exactly 24 response records across raw RiceChem are genuine empty submissions (student skipped question, earning Score 0).
   - *Strict Rule:* Preserved in canonical CSVs with `is_usable_for_supervised_training=False` and `exclusion_reason='empty_student_response'`. This prevents models from training on empty text strings.

---

### 2.2 DSA-RubricEval (Secondary Training Dataset)

1. **Small Student Cohort (N=5 Students):**
   - DSA-RubricEval provides excellent cognitive variety (12 questions spanning all 6 Bloom’s taxonomy levels), but all responses originate from **only 5 unique students** (`S1`, `S2`, `S3`, `S4`, `S5`).
   - Across 12 questions, this yields **60 student answer instances** (59 unique texts) and **300 criterion-level evaluations**.
   - *Risk:* The linguistic diversity, vocabulary variation, and syntactic structures represent a very small student cohort.
2. **Ambiguity in Score 1 Annotations:**
   - The 1–4 ordinal scale measures depth and completeness. Score 1 indicates inadequate or missing evidence.
   - Score 1 cannot be automatically converted to `MISCONCEPTION` without manual inspection because omitting an explanation is fundamentally different from asserting an erroneous algorithm.
   - *Mitigation:* Score 1 is mapped to `NO_CREDIT` (provisional).
3. **No Code Execution Ground Truth:**
   - Responses are descriptive explanations of algorithms rather than executable code scripts. The model learns conceptual explanation evaluation, not code syntax compilation.

---

### 2.3 Medly Marking Benchmark (Independent Evaluation Benchmark)

1. **Holistic Scores vs. Criterion-Level Granularity:**
   - Medly provides double-marked human examiner marks on an overall numerical scale (0–8, 0–12, 0–16) based on UK GCSE exam board multi-band level descriptors.
   - **Cannot Directly Validate Criterion-Level Accuracy:** Medly does **not** provide sentence-level or criterion-level binary presence/absence flags. Therefore, it **cannot directly validate criterion classification accuracy (Precision, Recall, F1)**.
   - **Separate Holistic Metrics Required:** Medly is reserved strictly for measuring how well an aggregated rubric score correlates with professional human marks, evaluated via:
     - Quadratic Weighted Kappa (QWK)
     - Pearson correlation ($r$)
     - Spearman rank correlation ($\rho$)
     - Mean Absolute Error (MAE)
   - **Strict Training Isolation:** Medly benchmark files are isolated in `benchmarks/` and must **never** be mixed into criterion-level training data.
2. **Multimodal Split (240 Handwritten Canvas PNGs):**
   - The 240 Mathematics records consist of handwritten student working stored as `.png` images.
   - Text-only transformer models cannot grade these without an external OCR or Vision-Language (VLM) extraction pipeline.
   - *Mitigation:* The English essays (240 typed `.txt` files) are cleanly isolated in `benchmarks/medly_english_benchmark.csv`.

---

### 2.4 Model Input Fields & Schema Availability by Dataset

AutoRubric strictly enforces schema honesty without fabricating unavailable data fields:

| Dataset | Role | Question / Context | Reference / Model Answer | Rubric / Criterion | Student Response | Model Inference Contract |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RiceChem** | Primary Train/Test | `prompt` (Scientific context & questions) | **NOT AVAILABLE** (None in raw data; not fabricated) | `criterion_name` (27 atomic criteria) | `student_response` (Verbatim chemistry text) | $\langle \text{Prompt}, \text{Criterion}, \text{Response} \rangle \to \text{Label}$ |
| **DSA-RubricEval** | Secondary Train/Eval | `question_id`, `bloom_level` | `model_answer` (Expert reference solution) | `rubric_name` (5 Bloom dimensions) | `response_text` (Verbatim algorithm text) | $\langle \text{Model Answer}, \text{Dimension}, \text{Response} \rangle \to \text{Score}$ |
| **Medly English** | Independent Benchmark | `question_text` (Literary extract & task) | **Multi-Band Descriptors** (`markscheme` with indicative content) | GCSE Band descriptors (Holistic) | `student_essay_text` (Verbatim typed essay) | $\langle \text{Prompt}, \text{Markscheme}, \text{Essay} \rangle \to \text{Holistic Mark}$ |
| **Medly Maths** | Multimodal Benchmark | `question_text` (Math problem stem) | **Multi-Band Descriptors** (`markscheme` with indicative working) | GCSE Band descriptors (Holistic) | `canvas_image_path` (Handwritten PNG) | $\langle \text{Prompt}, \text{Markscheme}, \text{Canvas Image} \rangle \to \text{Holistic Mark}$ |

---

## 3. Global AutoRubric Domain Coverage Matrix

AutoRubric's eventual commercial product requires evaluating both school and university subjects. The following matrix illustrates current empirical coverage vs. outstanding gaps:

```
========================================================================================================================
SUBJECT DOMAIN                    CURRENT DATASET COVERAGE        COVERAGE STATUS    REMEDIATION ROADMAP
========================================================================================================================
Chemistry (STEM)                  RiceChem (1,264 responses)       Verified High      In package (`ricechem_train/test.csv`)
Computer Science / DSA (College)  DSA-RubricEval (60 responses)    Moderate           In package (`dsa_rubriceval.csv`)
English Literature (High School)  Medly English (240 essays)       Evaluation Only    In package (`medly_english_benchmark.csv`)
Mathematics (High School)         Medly Maths (240 canvases)       Multimodal (PNG)   In package (`medly_maths_benchmark.csv`)
Physics / Biology (High School)   ALICE (German only, 16.5k rows)  Restricted (NC)    Excluded (Requires English annotation)
Software Engineering / TDD        JorGPT (183 local slice)         Validation Only    Separate qualitative evaluation
DBMS / Operating Systems          None                             ZERO DATA          Priority for proprietary data collection
History / Geography (Humanities)  None (Open criteria)             ZERO DATA          Priority for proprietary data collection
========================================================================================================================
```

---

## 4. Modeling Risks & Practical Recommendations

1. **Do Not Evaluate on In-Domain Random Splits:**  
   Always evaluate RiceChem on Q4 (unseen prompt) and DSA-RubricEval on held-out questions (`NQ010`–`NQ012`) to prevent memorization artifacts.
2. **Two-Stage Architecture is Mandatory for Long Text:**  
   Medly English essays average **274.3 words** (maximum 1,333 words). Directly passing full essays into 512-token models will truncate up to 60% of the submission. Use the `PropositionExtractor` pipeline to segment text before cross-encoding.
3. **Proprietary Data Collection is Required for Production:**  
   Public datasets demonstrate feasibility for Chemistry, CS, and English essays. Deploying AutoRubric for DBMS, OS, Networks, and History will require targeted institutional data partnerships.
