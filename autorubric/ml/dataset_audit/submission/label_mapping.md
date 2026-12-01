# AutoRubric Dataset Package — Label Mapping Specification

**Package Location:** `autorubric/ml/dataset_audit/submission/`  
**Date:** November 2026  
**Status:** Canonical Specification for AutoRubric Answer Checker  

---

## 1. Overview & Canonical Taxonomy

AutoRubric’s core answer checker evaluates whether a student response satisfies the specific conceptual demand of a rubric criterion. It outputs one of four canonical categorical labels:

$$\mathcal{Y} \in \{\mathbf{FULL\_CREDIT}, \mathbf{PARTIAL\_CREDIT}, \mathbf{MISCONCEPTION}, \mathbf{NO\_CREDIT}\}$$

### Canonical Definitions:
1. `FULL_CREDIT`: The student's response provides sound, scientifically/computationally accurate, and sufficient evidence directly demonstrating the rubric criterion.
2. `PARTIAL_CREDIT`: The student's response partially addresses the criterion; key components or causal steps are incomplete, but no fundamental contradiction is asserted.
3. `MISCONCEPTION`: The student's response asserts an active conceptual flaw, an inverted physical/computational model, or an invalid logical deduction directly violating domain principles.
4. `NO_CREDIT`: The criterion is unaddressed, omitted, irrelevant, or factually vacant (absence of evidence).

---

## 2. RiceChem Label Mapping Specification

RiceChem (Sonkar et al., AIED 2024) is the **Primary Training Dataset**. It evaluates 1,264 undergraduate chemistry responses across 27 conceptual rubric items and 8,876 evaluation pairs.

### Original Annotation Schema:
- In the raw data, each criterion is annotated as a boolean string (`True` or `False`).
- Annotations are **multi-label**: multiple criteria can be simultaneously `True` for the same response.

### Mapping Operational Rules:

```
========================================================================================================================
CRITERION TYPE              RAW ANNOTATION   MAPPED LABEL      OPERATIONAL JUSTIFICATION
========================================================================================================================
Positive Conceptual Claim   True             FULL_CREDIT       Student explicitly demonstrated criterion logic.
Positive Conceptual Claim   False            NO_CREDIT         Student omitted or failed to state criterion (absence).
Graded Partial Claim        True             PARTIAL_CREDIT    Incomplete/partial explanation per instructor rubric.
Graded Partial Claim        False            NO_CREDIT         Partial explanation not demonstrated.
Explicit Misconception Flag True             MISCONCEPTION     Flagged by instructor as active core charge calculation error.
Explicit Misconception Flag False            NO_CREDIT         Student did NOT commit this error (no credit on its own).
Withheld Benchmark Label    "" (blank)       UNLABELED         Ground-truth removed in upstream test split; excluded from training.
Empty Student Submission    Any              EXCLUDED (FLAG)   Student submitted blank response text; unusable for NLP training.
========================================================================================================================
```

### Critical Semantic Disambiguation:
- **`False` on a Positive Criterion = `NO_CREDIT` (Omission):**  
  A `False` evaluation signifies that the student did not mention or justify the concept. It must **never** be labeled `MISCONCEPTION`, because silence or omission is distinct from active contradiction.
- **`True` on an Error Flag = `MISCONCEPTION`:**  
  In RiceChem Q1, `Core charge calculation error` is an explicit negative criterion. When `True`, the student actively calculated core charge erroneously (e.g. subtracting core electrons incorrectly), justifying `MISCONCEPTION`.
- **Simultaneous Multi-Label Satisfaction:**  
  Each criterion evaluation pair is trained independently. A student answer may receive `FULL_CREDIT` on Criterion 1 (decreased repulsion) and `NO_CREDIT` on Criterion 5 (5th electron feels higher core charge).

---

## 3. DSA-RubricEval Label Mapping Specification

DSA-RubricEval (Sheikh et al., 2025/2026) is the **Secondary Training Dataset**. It provides 300 evaluations across 12 DSA questions (60 student responses, 59 unique texts, 5 students).

### Original Annotation Schema:
- Scores are integers on an ordinal **1 to 4 scale**, assigned across 5 rubric dimensions (Explanation, Comparison, Terminology, Logical Flow, Use Case) aligned with Bloom's taxonomy.
- Evaluated independently by 5 expert computer science faculty raters (ICC agreement analyzed).

### Mapping Operational Rules:

```
========================================================================================================================
ORIGINAL SCORE  ORIGINAL DEFINITION                      MAPPED LABEL       SAFETY STATUS  JUSTIFICATION
========================================================================================================================
Score 4         Exemplary: Complete & rigorous logic      FULL_CREDIT        SAFE           Surpasses proficiency standard.
Score 3         Proficient: Clear, correct demonstration FULL_CREDIT        SAFE           Meets core rubric requirement.
Score 2         Developing: Partial evidence / minor gaps PARTIAL_CREDIT     SAFE           Sound core with missing depth.
Score 1         Unsatisfactory: Inadequate / Omitted     NO_CREDIT          PROVISIONAL    Unmet criterion. See caution below.
========================================================================================================================
```

### Critical Semantic Disambiguation for Score 1:
- In DSA-RubricEval, Score 1 encompasses both **complete omission** and **severe inadequacy** (e.g. vague, circular definitions).
- Score 1 does **NOT** inherently signify an active conceptual misconception (such as reversing stack LIFO order or confusing singly and doubly linked lists).
- **Enforced Rule:** In `dsa_rubriceval.csv`, Score 1 is mapped strictly to `NO_CREDIT`. It is marked **Provisional**; it must never be converted to `MISCONCEPTION` without manual case-by-case textual verification.

---

## 4. Exclusion of Writing-Quality Trait Datasets

Datasets assessing rhetorical writing traits (ASAP-AES, ASAP++, CSEE) were evaluated during the audit and are **strictly excluded** from this canonical mapping:
- Scores in ASAP-AES/ASAP++ reflect sentence fluency, organization, conventions, and vocabulary choice.
- Mapping high essay fluency scores to `FULL_CREDIT` would corrupt AutoRubric's answer checker into rewarding verbose, empty student responses rather than conceptual accuracy.
- Writing quality datasets belong exclusively in an independent stylistic feedback module, not the factual answer checker.

---

## 5. Input Schema & Model Inference Fields by Dataset

AutoRubric strictly enforces that **no reference answers are fabricated** when they do not exist upstream:

```
========================================================================================================================
DATASET ARTIFACT    QUESTION / PROMPT  REFERENCE ANSWER     CRITERION / RUBRIC   STUDENT RESPONSE   INFERENCE SIGNATURE
========================================================================================================================
RiceChem            Available (prompt) NOT AVAILABLE        Available (crit)     Available (resp)   <Prompt, Crit, Resp> -> Label
DSA-RubricEval      Available (qid)    Available (model)    Available (rubric)   Available (resp)   <Model, Rubric, Resp> -> Score
Medly English       Available (q_text) Multi-Band Descr.    Holistic Markscheme  Available (essay)  <Prompt, Scheme, Essay> -> Mark
Medly Maths         Available (q_text) Multi-Band Descr.    Holistic Markscheme  Handwritten PNG    <Prompt, Scheme, Image> -> Mark
========================================================================================================================
```

- **RiceChem Detail:** Target knowledge is defined entirely by the prompt context and criterion statement; no reference answer column exists in raw files.
- **DSA-RubricEval Detail:** Includes expert reference solutions in `model_answer`, enabling reference-comparative evaluation.
- **Medly Detail:** Official UK GCSE multi-band mark schemes provide indicative content rather than a single monolithic answer string.

---

## 6. Summary of Preserved Fields

To ensure full provenance and prevent information loss, all canonical submission CSV files preserve:
1. `original_label` / `original_score`: Verbatim raw annotation (`True`/`False` or `1`–`4`).
2. `mapped_label`: AutoRubric canonical label (`FULL_CREDIT`, `PARTIAL_CREDIT`, `MISCONCEPTION`, `NO_CREDIT`).
3. `mapping_justification`: Human-readable reason for the mapping assignment.
4. `prompt` / `question_id`: Full prompt context and identifier.
5. `student_response`: Raw student text untouched.
