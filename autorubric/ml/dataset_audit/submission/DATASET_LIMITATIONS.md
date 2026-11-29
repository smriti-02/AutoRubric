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

1. **Severe Question Diversity Bottleneck (N=4 Questions):**
   - RiceChem contains **1,264 student responses**, but they are distributed across **only 4 unique chemistry exam questions** (`Q1`, `Q2`, `Q3`, `Q4`).
   - *Risk:* A model trained on a random student split easily memorizes question-specific keywords (e.g. "silicon", "Coulomb", "hybridization") rather than learning general scientific reasoning.
   - *Mitigation:* We enforced Leave-One-Question-Out (LOQO) partitioning (`ricechem_train.csv` has Q1–Q3; `ricechem_test.csv` has Q4). However, evaluating on only 1 held-out question (Q4, 300 responses, 1,800 pairs) introduces higher statistical variance.
2. **Narrow Subject Domain:**
   - Content is restricted to undergraduate introductory general chemistry (Coulomb's Law, ionization energy, Bohr model, valence bond hybridization). It provides no direct supervision for physics mechanics, organic synthesis, or humanities.
3. **Imbalanced Misconception Coverage:**
   - While RiceChem is the only public corpus with explicit misconception flags, only Q1 contains a dedicated named misconception column (`Core charge calculation error`). Misconception supervision is absent in Q2, Q3, and Q4.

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
   - Medly provides double-marked examiner scores on an overall numerical scale (0–8, 0–12, 0–16) based on GCSE exam board level descriptors.
   - It does **not** provide binary presence/absence flags for atomic criteria.
   - *Role:* Medly cannot directly evaluate criterion-level predictions without an aggregation module that sums predicted criterion credits into a total score.
2. **Multimodal Split (240 Handwritten Canvas PNGs):**
   - The 240 Mathematics records consist of handwritten student working stored as `.png` images.
   - Text-only transformer models cannot grade these without an external OCR or Vision-Language (VLM) extraction pipeline.
   - *Mitigation:* The English essays (240 typed `.txt` files) are cleanly isolated in `benchmarks/medly_english_benchmark.csv`.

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
