# AutoRubric Dataset Schema & Label Audit Report

**Audit Target:** Empirical Schema, Feature Representation, and Label System Analysis for AutoRubric Answer Checker (Second-Pass Verified)  
**Audit Directory:** `autorubric/ml/dataset_audit/`  
**Date of Audit:** November 2026  
**Auditor:** Senior ML Research Engineer & Dataset Engineer  

---

## 1. Executive Summary & Schema Typology

AutoRubric's answer checker is designed to evaluate student responses against questions, reference answers, and specific rubric criteria across STEM, Humanities, and Computer Science. The target inference contract requires evaluating whether a student answer demonstrates the specific knowledge demanded by an individual criterion and assigning one of four canonical labels:
- `FULL_CREDIT` (Criterion completely satisfied with sound reasoning)
- `PARTIAL_CREDIT` (Criterion partially addressed; key elements missing or incomplete)
- `MISCONCEPTION` (Active conceptual contradiction, flawed physical/computational model, or invalid logic)
- `NO_CREDIT` (Criterion entirely omitted, unstated, or factually vacant)

To evaluate how publicly available datasets align with this contract, we analyzed the raw schemas, feature representations, and label semantics of 10 candidate datasets.

### Dataset Schema Typology Classification

| Type | Definition | Candidate Datasets | Direct Suitability for Criterion Checker |
| :--- | :--- | :--- | :--- |
| **TYPE A** | Fine-grained, criterion-level human grades on specific rubric dimensions | **RiceChem**, **DSA-RubricEval**, **ALICE** | **Primary Gold-Standard**: Input contains `(Question, Criterion, Student Answer)` and targets criterion mastery. |
| **TYPE B** | Multi-rater or single-rater overall numerical grades with qualitative feedback/mark schemes | **JorGPT**, **Medly Marking Benchmark**, **Mohler ASAG** | **High-Value Supplementary / Evaluation**: Provides benchmark ground truth for end-to-end score calibration and feedback generation. |
| **TYPE C** | Categorical correctness labels or binary scoring on short answers | **ASAG2024** (Beetle, SciEntsBank, SAF, DigiKlausur) | **Supplementary Pre-training / Binary Transfer**: Supervised short-phrase correctness without rubric disentanglement. |
| **TYPE D** | Holistic writing quality, trait rubrics (cohesion, grammar, prompt adherence) on long essays | **ASAP-AES**, **ASAP++**, **CSEE** | **Transfer Only (Essay Quality / Domain Fluency)**: Rubrics measure linguistic presentation rather than subject-matter conceptual accuracy. |
| **TYPE E** | Reference answers and prompts with uncurated, synthetic, or non-human evaluations | *None in core audit* (all evaluated sets possess human annotations) | N/A |

---

## 2. Dataset-by-Dataset Schema & Label Audit

---

### 2.1 RiceChem (D_Rice_Chem)

- **Source / Repository:** Hugging Face `nlpatunt/D_Rice_Chem` / ArXiv 2404.14316 / Sonkar et al. (AIED 2024)
- **Domain:** Chemistry (College-level General Chemistry: Quantum mechanics, Bohr model, Ionization energy, Molecular orbital/Valence bond theory)
- **Educational Level:** Undergraduate (Rice University General Chemistry)
- **Typology:** **TYPE A** (Fine-grained criterion-level binary human labels)
- **Scale:** 1,264 student responses across 4 exam questions (`Q1`, `Q2`, `Q3`, `Q4`), evaluated on 27 conceptual criteria, yielding 8,876 criterion-level evaluation pairs.

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `id` / `question_id` | String | Identifier (`Q1`, `Q2`, `Q3`, `Q4`) corresponding to multi-part conceptual chemistry exam questions | Question ID |
| `Prompt` | String | Full scientific prompt text including context, equations, and sub-questions | Question Prompt |
| `student_response` | String | Raw verbatim student written response (typed LaTeX + text, unedited) | Student Answer |
| `Score` | Float | Total holistic human score awarded (ranges from 0.0 to 9.0) | Overall Score |
| `Comments` | String | Free-form human grader remarks and deduction notes | Grader Feedback |
| `Adjustment` | Float | Post-hoc score adjustment if applicable | Metadata |
| Conceptual Rubric Columns (27 criteria across Q1-Q4) | Boolean (`True` / `False`) | Explicit binary presence/absence flags for specific conceptual claims | **Criterion-Level Target Label** |
| Administrative Error Columns (`incorrect`, `Blank`, `Incorrect statement included`, etc.) | Boolean (`True` / `False`) | Catch-all flags for blank or incorrect submissions | Administrative Flags |

#### Rubric Criteria Inventory (Sample across Q1 & Q2)
- `correctly cites decreased electron electron repulsion` (Positive Conceptual Claim)
- `relates decreased electron electron repulsion to decreased potential energy` (Positive Conceptual Claim)
- `3rd and 4th electrons ionized feel same core charge` (Positive Conceptual Claim)
- `3rd and 4th electrons ionized from n=3 shell and have same radius` (Positive Conceptual Claim)
- `5th electron ionized from n=2 shell and feels higher core charge` (Positive Conceptual Claim)
- `5th electron ionized from n=2 shell and has smaller radius` (Positive Conceptual Claim)
- `correctly explains relationship of potential energy to ionization energy` (Positive Conceptual Claim)
- `partially explains relationship between potential energy and ionization energy` (Graded Partial Claim)
- `Core charge calculation error` (Explicit Misconception Flag)

#### Multi-Label Nature & Semantics
- **Multi-Label Independence:** Multiple criteria can be simultaneously satisfied on the same student answer.
- **Distinguishing Omission from Contradiction:**
  - A positive criterion evaluated as `False` indicates that the student **omitted or did not demonstrate** that specific knowledge. It does **not** signify an active contradiction. Safe mapping: `NO_CREDIT`.
  - A positive partial criterion evaluated as `True` indicates incomplete reasoning. Safe mapping: `PARTIAL_CREDIT`.
  - An explicit error flag (e.g., `Core charge calculation error = True`) indicates an active conceptual mistake. Safe mapping: `MISCONCEPTION`.

#### Masked Real Sample Records
```json
[
  {
    "question_id": "Q1",
    "prompt": "When studying the emission sources within the Milky Way, a satellite detected interplanetary clouds containing silicon atoms that have lost five electrons. b) The ionization energies corresponding to the removal of the 3rd, 4th, and 5th electrons from a silicon atom are 3349, 4356, and 16091 kJ/mol, respectively. Explain why the removal of each subsequent electron requires more energy...",
    "student_response": "Coulomb's Law takes into consideration really three things: electron-electron repulsion, nuclear charge (Z_eff), and radius. As you remove electrons, there is less electron-electron repulsion, meaning that the potential energy decreases, so more energy is required to remove the next electron. The 3rd and 4th electrons are in the n=3 shell, so they feel the same core charge and have similar radii. However, the 5th electron is being removed from the n=2 shell, which has a much smaller radius and feels a higher core charge...",
    "score": 5.0,
    "criteria_evaluations": {
      "correctly cites decreased electron electron repulsion": true,
      "relates decreased electron electron repulsion to decreased potential energy": true,
      "3rd and 4th electrons ionized feel same core charge": true,
      "3rd and 4th electrons ionized from n=3 shell and have same radius": true,
      "5th electron ionized from n=2 shell and feels higher core charge": false,
      "5th electron ionized from n=2 shell and has smaller radius": false,
      "correctly explains relationship of potential energy to ionization energy": false,
      "Core charge calculation error": false,
      "partially explains relationship between potential energy and ionization energy": true
    }
  },
  {
    "question_id": "Q1",
    "prompt": "When studying the emission sources within the Milky Way... [Silicon Ionization]",
    "student_response": "The removal of each additional electron requires more energy because as electrons are being taken away, the electrons in the valence shell are experiencing a higher core charge. For example, the third and fourth electrons to be removed feel a core charge of 14-10=4 while the fifth experiences a core charge of 14-2=12. Because the fifth electron is in the n=2 shell, it is closer to the nucleus and requires significantly more energy to remove.",
    "score": 6.5,
    "criteria_evaluations": {
      "correctly cites decreased electron electron repulsion": true,
      "relates decreased electron electron repulsion to decreased potential energy": true,
      "3rd and 4th electrons ionized feel same core charge": true,
      "3rd and 4th electrons ionized from n=3 shell and have same radius": false,
      "5th electron ionized from n=2 shell and feels higher core charge": true,
      "5th electron ionized from n=2 shell and has smaller radius": true,
      "correctly explains relationship of potential energy to ionization energy": true,
      "Core charge calculation error": true,
      "partially explains relationship between potential energy and ionization energy": false
    }
  },
  {
    "question_id": "Q1",
    "prompt": "When studying the emission sources within the Milky Way... [Silicon Ionization]",
    "student_response": "The removal of each additional electron requires more energy than the removal of the previous electron due to a decrease in electron-electron repulsion. In Si, the electrons experience positive attraction to the nucleus and electron-repulsion from each other that can be modeled with Coulomb's Law. As each electron is removed, the remaining electrons experience less repulsion, causing the electron cloud to contract, thereby increasing the attraction to the nucleus.",
    "score": 6.0,
    "criteria_evaluations": {
      "correctly cites decreased electron electron repulsion": true,
      "relates decreased electron electron repulsion to decreased potential energy": true,
      "3rd and 4th electrons ionized feel same core charge": true,
      "3rd and 4th electrons ionized from n=3 shell and have same radius": true,
      "5th electron ionized from n=2 shell and feels higher core charge": true,
      "5th electron ionized from n=2 shell and has smaller radius": true,
      "correctly explains relationship of potential energy to ionization energy": false,
      "Core charge calculation error": false,
      "partially explains relationship between potential energy and ionization energy": false
    }
  }
]
```

---

### 2.2 DSA-RubricEval

- **Source / Repository:** GitHub `javedkhansheikh-ship-it/DSA-RubricEval`
- **Domain:** Computer Science (Data Structures & Algorithms: Arrays, Linked Lists, Stacks, Binary Trees, Recursion, Time/Space Complexity)
- **Educational Level:** Undergraduate (CS2 / Intermediate Data Structures)
- **Typology:** **TYPE A** (Fine-grained multi-evaluator criterion scoring across Bloom's Taxonomy)
- **Scale:** 60 student answers (59 unique texts across 5 students) on 12 DSA questions, evaluated across 5 rubric dimensions, yielding 300 criterion-level evaluations in the NLP CSV.

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `QID` | String | Question identifier across 12 DSA topics | Question ID |
| `BloomLevel` | String | Cognitive level under Bloom's Taxonomy: `Remember`, `Understand`, `Apply`, `Analyze`, `Evaluate`, `Create` | Cognitive Depth |
| `RubricID` / `Rubric` | String | Specific rubric dimension: `Explanation`, `Comparison`, `Terminology`, `Logical Flow`, `Use Case` | **Rubric Criterion** |
| `StudentID` | String | Anonymized student identifier (`S1` to `S5`) | Student ID |
| `ResponseText` | String | Full technical explanation written by the student | Student Answer |
| `ModelAnswer` | String | Expert benchmark solution provided by curriculum authors | Reference Answer |
| `Score` | Integer | Consensus/average human mark on the criterion (1 to 4) | **Criterion-Level Target Label** |

#### Label Distribution & Semantics (Scale: 1 to 4)
- **1 (Unsatisfactory / Inadequate):** 5.67%. Criterion omitted or completely failed. Safe mapping: `NO_CREDIT`.
- **2 (Developing / Incomplete):** 47.67%. Partial understanding, imprecise terminology, minor omissions. Safe mapping: `PARTIAL_CREDIT`.
- **3 (Proficient / Competent):** 37.00%. Clear conceptual correctness, correct algorithms, sound explanation. Safe mapping: `FULL_CREDIT`.
- **4 (Exemplary / Comprehensive):** 9.67%. Rigorous mathematical/computational justification. Safe mapping: `FULL_CREDIT`.
- *Caution on Misconception Mapping:* Score 1 does **NOT** equal `MISCONCEPTION`. Score 1 denotes lack of demonstrated competence; it requires textual inspection to determine if an active computational misconception exists.

#### Masked Real Sample Records
```json
[
  {
    "bloom_level": "Remember",
    "rubric_criterion": "Explanation (NQ001_Expl)",
    "student_id": "S1",
    "response_text": "A circular list allows for efficient traversal from the last node back to the first, enabling continuous looping without needing extra checks, unlike a doubly linked list.",
    "model_answer": "A circular linked list offers advantage of efficient traversal from the last to the first node without needing additional checks or pointers, as the last node automatically links back to the first. This structure is ideal for applications requiring continuous cycling like round-robin scheduling.",
    "criterion_score": 3
  },
  {
    "bloom_level": "Remember",
    "rubric_criterion": "Explanation (NQ001_Expl)",
    "student_id": "S2",
    "response_text": "Memmory efficiency, simplified deletion, continues looping, ease traversal etc.",
    "model_answer": "A circular linked list offers advantage of efficient traversal from the last to the first node without needing additional checks or pointers...",
    "criterion_score": 2
  },
  {
    "bloom_level": "Remember",
    "rubric_criterion": "Explanation (NQ001_Expl)",
    "student_id": "S3",
    "response_text": "circular linked list is more memory efficient than doubly linked list because doubly linked list contains pointers to both next and previous nodes along with data field but whereas circular linked just has data in both previous and next nodes.",
    "model_answer": "A circular linked list offers advantage of efficient traversal from the last to the first node without needing additional checks or pointers...",
    "criterion_score": 3
  }
]
```

---

### 2.3 Medly Marking Benchmark

- **Source / Repository:** GitHub `medlyai/medly-marking-benchmark`
- **Domain:** English Language & Mathematics (Secondary Education)
- **Educational Level:** GCSE (UK Secondary Education / High School Grade 10)
- **Typology:** **TYPE B** (Double-marked human examiner scores with official exam board mark schemes)
- **Scale:** 480 total multimodal submissions (240 typed English essays, 240 handwritten math canvas PNGs) across 12 questions.

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `answer_id` | String | Unique student script identifier (`eng_0001`, `math_0001`) | Script ID |
| `question_id` | String | Exam question identifier (`english_01` to `english_06`, `maths_01` to `maths_06`) | Question ID |
| `subject` | String | Subject area: `english` or `maths` | Subject Domain |
| `modality` | String | Submission format: `typed` (English essays) or `canvas` (Handwritten Math PNGs) | Modality / Input Format |
| `answer_file` | String | Relative path to external essay text file or canvas image | Asset File Path |
| `markmax` | Integer | Total maximum marks available for the question (8, 12, 16 marks) | Maximum Score |
| `examiner_1_mark` | Integer | Independent score awarded by senior accredited UK GCSE examiner 1 | Human Score 1 |
| `examiner_2_mark` | Integer | Independent score awarded by senior accredited UK GCSE examiner 2 | Human Score 2 |
| `question_text` | String | Full literary extract and assessment objective prompt | Question Prompt |
| `markscheme` | String | Official exam board mark scheme with multi-level bands (Level 1 to Level 4) | Rubric / Mark Scheme |

#### Modality Breakdown & Text Word Statistics
- **240 Typed English Essays:** Mean: **274.25 words**, Median: **224.50 words**, Min: **1 word**, Max: **1,333 words**, P25: **145.75 words**, P75: **377.50 words**.
- **240 Handwritten Maths Canvases:** External PNG images requiring vision-language processing.
- **Inter-Examiner Agreement (English):** Exact agreement: 50.62%; within $\pm 1$ mark: 72.50%.
- **Role in AutoRubric:** Primary independent holistic benchmark. Evaluates whether AutoRubric’s criterion predictions aggregate reliably to human examiner band distributions.

---

### 2.4 JorGPT

- **Source / Repository:** Zenodo Record `18981627` / GitHub `jorgpt_repo`
- **Domain:** Computer Science (Software Engineering: TDD, Spring Boot, Java, C)
- **Educational Level:** Undergraduate University Level
- **Typology:** **TYPE B** (Overall professor scores with qualitative feedback)
- **Scale:** 183 student responses in local downloaded slice (3,041 total in Zenodo archive) across 10 questions.

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `question_id` | String | Technical CS question identifier | Question ID |
| `question_text` | String | In-depth architectural/coding question | Question Prompt |
| `ideal_answer` | String | Model reference answer authored by professors | Reference Answer |
| `student_answer` | String | Verbatim student explanation | Student Answer |
| `teacher_grade` | Float | Official professor grade out of 10.0 (Scale: 0.0 - 10.0) | Human Overall Score |
| `teacher_feedback` | String | Detailed qualitative human professor feedback explaining deductions | Evaluator Feedback |

#### Role in AutoRubric
- Holistic scores and unstructured feedback cannot be mapped directly to a single criterion without text decomposition.
- **Operational Verdict:** Retain as a validation benchmark for qualitative feedback gap detection and LLM-as-a-judge correlation.

---

### 2.5 ALICE / ALICE-LP

- **Source / Repository:** ACL Anthology `2026.emnlp-main.667` / GitHub `alice`
- **Domain:** Secondary School Science (Physics, Chemistry, Biology, Mathematics — German language)
- **Educational Level:** High School / Secondary (Grades 7-10)
- **Typology:** **TYPE A** (Fine-grained multi-dimensional rubric scoring across Knowledge Elements and Scientific Skills)
- **Scale:** 16,572 student answers across 112 questions (10,781 in `train.json`, 2,695 in `test_ua.json`, 3,096 in `test_uq.json`).

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `id` | String | Unique student submission identifier | Submission ID |
| `question_id` | String | Question identifier across 112 science questions | Question ID |
| `subject` | String | Science discipline: `physik`, `chemie`, `bio`, `mathematik` | Domain Subject |
| `prompt` | String | Detailed scientific question prompt | Question Prompt |
| `solution` | String | Authoritative reference solution | Reference Answer |
| `student_answer` | String | Verbatim German text written by student | Student Answer |
| `knowledge_elements` | Dict[str, Int] | Sub-rubric scores (0 to 3) for specific conceptual knowledge elements | **Criterion-Level Concept Score** |
| `skills` | Dict[str, Int] | Sub-rubric scores (0 to 3) for specific scientific competencies | **Criterion-Level Skill Score** |

#### Role in AutoRubric
- Gold-standard multi-rubric dataset, but restricted by German language and CC BY-NC-SA 4.0 non-commercial license.
- **Operational Verdict:** Dedicated research benchmark for multi-aspect and cross-lingual transfer experiments.

---

## 3. Label Mapping Feasibility Matrix to AutoRubric

| Dataset | Original Label Format | Can Map to `FULL_CREDIT`? | Can Map to `PARTIAL_CREDIT`? | Can Map to `MISCONCEPTION`? | Can Map to `NO_CREDIT`? | Mapping Safety Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RiceChem** | Binary `True`/`False` per criterion | Yes (`True` on positive) | Yes (`True` on partial criteria) | **Yes** (Explicit misconception criteria) | Yes (`False` on positive = omission) | **SAFE (Preserves Semantics)** |
| **DSA-RubricEval** | 1 to 4 Discrete per dimension | Yes (Scores 3 & 4) | Yes (Score 2) | Needs manual review (Score 1 is ambiguous) | Yes (Score 1 = unmet / omitted) | **SAFE for 3-class; AMBIGUOUS for Misconception** |
| **ALICE** | 0 to 3 per Knowledge Element | Yes (Score 3) | Yes (Score 2) | No (Unlabeled) | Yes (Scores 0 & 1) | **SAFE (German Research Only)** |
| **Medly** | Multi-band GCSE Marks | Yes (Band 4) | Yes (Bands 2 & 3) | Indirect (Examiner notes) | Yes (Band 1) | **UNCHANGED (Holistic Benchmark)** |
| **JorGPT** | 0-10 Continuous + Feedback | Yes ($\ge 8.5$) | Yes ($5.0 - 8.0$) | Identified in teacher feedback | Yes ($< 4.0$) | **UNCHANGED (Validation Only)** |
| **Mohler ASAG** | 0-5 Average Continuous | Yes ($\ge 4.5$) | Yes ($2.5 - 4.0$) | No | Yes ($< 2.5$) | **SUPPLEMENTARY BINARY TRANSFER** |
| **ASAG2024** | 0.0, 0.5, 1.0 Normalized | Yes ($1.0$) | Yes ($0.5$) | No | Yes ($0.0$) | **SUPPLEMENTARY SHORT-ANSWER** |
| **CSEE** | Trait Scores (0-5) | No (Linguistic) | No (Linguistic) | No | No | **INCOMPATIBLE (Writing Quality)** |
| **ASAP++** | 6 Traits (1-6 scale) | No (Rhetorical) | No (Rhetorical) | No | No | **INCOMPATIBLE (Writing Quality)** |
| **ASAP-AES** | Holistic Rater Sums | No (Essay Length bias) | No (Essay Length bias) | No | No | **INCOMPATIBLE (Writing Quality)** |

---

## 4. Key Takeaways for AutoRubric Model Architecture

1. **Only RiceChem and DSA-RubricEval natively provide fine-grained, criterion-level human annotations in English for technical and scientific domains.**
2. **RiceChem is the ONLY public dataset with dedicated, human-labeled misconception flags.**
3. **`False` in RiceChem means OMISSION, not CONTRADICTION.** A student omitting a point must receive `NO_CREDIT`, not `MISCONCEPTION`.
4. **Score 1 in DSA-RubricEval indicates INADEQUATE DEMONSTRATION.** It must not be forced into `MISCONCEPTION` without text-level verification.
5. **Essay scoring datasets (ASAP, CSEE) grade rhetorical coherence, vocabulary sophistication, and grammar—NOT factual correctness.** Feeding them directly into an answer checker will corrupt the model.
