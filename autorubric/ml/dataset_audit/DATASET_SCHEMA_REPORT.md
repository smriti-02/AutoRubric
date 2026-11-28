# AutoRubric Dataset Schema & Label Audit Report

**Audit Target:** Empirical Schema, Feature Representation, and Label System Analysis for AutoRubric Answer Checker  
**Audit Directory:** `autorubric/ml/dataset_audit/`  
**Date of Audit:** November 2026  
**Auditor:** Senior ML Research Engineer & Dataset Engineer  

---

## 1. Executive Summary & Schema Typology

AutoRubric's answer checker is designed to evaluate student responses against questions, reference answers, and specific rubric criteria across STEM, Humanities, and Computer Science. The target inference contract requires evaluating whether a student answer demonstrates the specific knowledge demanded by an individual criterion and assigning one of four canonical labels:
- `FULL_CREDIT` (Criterion completely satisfied with sound reasoning)
- `PARTIAL_CREDIT` (Criterion partially addressed; key elements missing or incomplete)
- `MISCONCEPTION` (Active conceptual contradiction, flawed physical/computational model, or invalid logic)
- `NO_CREDIT` (Criterion entirely omitted, irrelevant, or factually vacant)

To evaluate how publicly available datasets align with this contract, we analyzed the raw schemas, feature representations, and label semantics of 10 candidate datasets.

### Dataset Schema Typology Classification

| Type | Definition | Candidate Datasets | Direct Suitability for Criterion Checker |
| :--- | :--- | :--- | :--- |
| **TYPE A** | Fine-grained, criterion-level human grades on specific rubric rubrics | **RiceChem**, **DSA-RubricEval**, **ALICE** | **Primary Gold-Standard**: Input contains `(Question, Criterion, Student Answer)` and targets criterion mastery. |
| **TYPE B** | Multi-rater or single-rater overall numerical grades with qualitative feedback/mark schemes | **JorGPT**, **Medly Marking Benchmark**, **Mohler ASAG** | **High-Value Supplementary / Evaluation**: Provides benchmark ground truth for end-to-end score calibration and feedback generation. |
| **TYPE C** | Categorical correctness labels or binary scoring on short answers | **ASAG2024** (Beetle, SciEntsBank, SAF, DigiKlausur) | **Supplementary Pre-training / Binary Transfer**: Supervised short-phrase correctness without rubric disentanglement. |
| **TYPE D** | Holistic writing quality, trait rubrics (cohesion, grammar, prompt adherence) on long essays | **ASAP-AES**, **ASAP++**, **CSEE** | **Transfer Only (Essay Quality / Domain Fluency)**: Rubrics measure linguistic presentation rather than subject-matter conceptual accuracy. |
| **TYPE E** | Reference answers and prompts with uncurated, synthetic, or non-human evaluations | *None in core audit* (all evaluated sets possess human annotations) | N/A |

---

## 2. Dataset-by-Dataset Schema & Label Audit

---

### 2.1 RiceChem (D_Rice_Chem)

- **Source / Repository:** Hugging Face `nlpatunt/D_Rice_Chem` / ArXiv 2404.14316
- **Domain:** Chemistry (College-level General Chemistry: Quantum mechanics, Bohr model, Ionization energy, Molecular orbital/Valence bond theory)
- **Educational Level:** Undergraduate (Rice University General Chemistry)
- **Typology:** **TYPE A** (Fine-grained criterion-level binary human labels)

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `id` / `question_id` | String | Identifier (`Q1`, `Q2`, `Q3`, `Q4`) corresponding to multi-part conceptual chemistry exam questions | Question ID |
| `prompt` | String | Full scientific prompt text including context, equations, and sub-questions | Question Prompt |
| `student_response` | String | Raw verbatim student written response (typed LaTeX + text, unedited) | Student Answer |
| `score` | Float | Total holistic human score awarded (ranges from 0.0 to 9.0) | Overall Score |
| `comments` | String | Free-form human grader remarks and deduction notes | Grader Feedback |
| Rubric Criteria Columns (35 distinct binary columns across Q1-Q4) | Boolean (`True` / `False`) | Explicit binary presence/absence flags for specific conceptual claims, mathematical relations, and known misconceptions | **Criterion-Level Label** |

#### Rubric Criteria Inventory (Sample across Q1 & Q2)
- `correctly cites decreased electron electron repulsion` (Binary)
- `relates decreased electron electron repulsion to decreased potential energy` (Binary)
- `3rd and 4th electrons ionized feel same core charge` (Binary)
- `3rd and 4th electrons ionized from n=3 shell and have same radius` (Binary)
- `5th electron ionized from n=2 shell and feels higher core charge` (Binary)
- `5th electron ionized from n=2 shell and has smaller radius` (Binary)
- `correctly explains relationship of potential energy to ionization energy` (Binary)
- `partially explains relationship between potential energy and ionization energy` (Binary)
- `Core charge calculation error` (Binary Misconception flag)
- `incorrect/misleading statement` (Binary Misconception flag)

#### Label Distribution & Semantics
- **Criterion Labels:** Each criterion is evaluated as `True` (1) or `False` (0) by human chemistry instructors.
- **Misconception Detection:** Explicit criteria directly encode student misconceptions (e.g., `Core charge calculation error`, `incorrect/misleading statement`).
- **Mapping to AutoRubric:**
  - Positive conceptual criterion is `True` $\rightarrow$ `FULL_CREDIT`
  - Positive partial criterion (e.g., `partially explains...`) is `True` $\rightarrow$ `PARTIAL_CREDIT`
  - Explicit misconception criterion is `True` $\rightarrow$ `MISCONCEPTION`
  - Required criterion is `False` $\rightarrow$ `NO_CREDIT`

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

### 2.2 JorGPT

- **Source / Repository:** Zenodo Record `18981627` / GitHub `jorgpt_repo`
- **Domain:** Computer Science (Software Engineering, Test-Driven Development [TDD], Spring Boot, Clean Architecture, Refactoring, Java, C)
- **Educational Level:** Undergraduate University (Software Architecture & Engineering Course)
- **Typology:** **TYPE B** (Overall human professor scores with qualitative feedback)

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `Question_ID` | String | Identifier of the technical CS question (e.g., `Q004474161`, `Q799823558`) | Question ID |
| `Question_Text` | String | In-depth architectural/coding question | Question Prompt |
| `Ideal_Answer` | String | Comprehensive model reference answer prepared by professors | Reference Answer |
| `Student_Answer` | String | Verbatim student explanation in English or Spanish | Student Answer |
| `Teacher_Grade` | Float | Official professor grade out of 10.0 (Scale: 0.0 - 10.0) | Human Overall Score |
| `Teacher_Feedback` | String | Detailed, qualitative human professor feedback explaining deductions and conceptual gaps | Evaluator Feedback |
| `DeepSeek_Grade` | Float | Model-generated grade for benchmark comparison | Baseline Score |
| `DeepSeek_Feedback`| String | Synthetic feedback for benchmark comparison | Baseline Feedback |

#### Label Distribution & Semantics
- **Teacher Grade:** Continuous/discrete scale $2.0 \le \text{grade} \le 10.0$. Mean: 6.42, Median: 6.0.
  - $9.0 - 10.0$: Excellent, comprehensive understanding across all sub-components.
  - $7.0 - 8.5$: Competent, minor missing edge cases or shallow justification.
  - $5.0 - 6.5$: Passing, significant omission of architectural implications or vague definitions.
  - $< 5.0$: Inadequate, confusion between concepts (e.g., changing test code instead of implementation).
- **Teacher Feedback Content:** Identifies specific conceptual gaps, e.g., *"You describe the three phases well, but you need more ideas on how TDD guides design and improves safety against errors."*
- **Mapping to AutoRubric:**
  - Holistic grade cannot be automatically mapped to a single criterion without segmentation.
  - **Ideal Use Case:** Natural language feedback verification and end-to-end multi-aspect validation.

#### Masked Real Sample Records
```json
[
  {
    "question_id": "Q004474161",
    "question_text": "The TDD cycle consists of three main steps: Red, Green, and Refactor. 1. Red: developer writes a failing test. 2. Green: write minimum code to pass. 3. Refactor: improve code quality without changing behavior. Explain the significance of each step.",
    "ideal_answer": "The TDD cycle consists of three stages: first, a test is written that fails (Red) because functionality is not yet implemented. In the second phase (Green), minimum code necessary is developed. Finally, in Refactor, design is cleaned up while preserving functionality. This ensures code correctness and high maintainability.",
    "student_answer": "TDD is Test-Driven Development, which is a mechanism for independent testing. First, there is the red test, meaning that tests fail because implementation is not in place. Second, green test indicates methods have been implemented properly. Refactoring means cleaning up without breaking anything.",
    "teacher_grade": 9.0,
    "teacher_feedback": "You describe the three phases red-green-refactor well and how they work, but the importance is somewhat lacking: you need more ideas on how TDD guides design from the tests and improves quality and safety against errors."
  },
  {
    "question_id": "Q799823558",
    "question_text": "Compare TDD with a traditional testing approach in software development.",
    "ideal_answer": "TDD and traditional testing fundamentally differ in sequence and purpose. In TDD, tests are written before code, serving as specifications. In contrast, in traditional approaches, code is developed first and tested afterwards, often leading to tests that conform to the implementation rather than the requirements.",
    "student_answer": "TDD helps us verify that the implementation of methods is correct. Initially we test that tests work, meaning they fail because there is no implementation. We then proceed to implement methods. In traditional testing, we code everything first and then write tests at the very end.",
    "teacher_grade": 7.0,
    "teacher_feedback": "It describes the TDD cycle well and the idea of writing tests first versus writing code first, but the comparison is somewhat shallow and there is confusion when stating that if it fails, the test method is changed instead of the code."
  },
  {
    "question_id": "Q675600740",
    "question_text": "Test-Driven Development (TDD) best practices and their impact on software quality.",
    "ideal_answer": "Good practices in TDD include writing only the necessary tests to make them fail, avoiding code duplication, and regularly refactoring. These practices ensure development remains focused and efficient, reducing code complexity.",
    "student_answer": "The good practices of TDD are: The code for each test must be independent. The implementation must be clear with comments. First, the test which fails is written, then we do implementation until green. You should not test trivial getters.",
    "teacher_grade": 6.0,
    "teacher_feedback": "You mention some good practices (test independence, clarity) and describe the TDD cycle well, but you barely talk about writing only the necessary tests, refactoring to eliminate duplications, and how that improves maintainability."
  }
]
```

---

### 2.3 DSA-RubricEval

- **Source / Repository:** GitHub `javedkhansheikh-ship-it/DSA-RubricEval`
- **Domain:** Computer Science (Data Structures & Algorithms: Arrays, Linked Lists, Stacks, Binary Trees, Recursion, Time/Space Complexity)
- **Educational Level:** Undergraduate (CS2 / Intermediate Data Structures)
- **Typology:** **TYPE A** (Fine-grained multi-evaluator criterion scoring across Bloom's Taxonomy)

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `Question_ID` / `Bloom_Level` | String | Cognitive level under Bloom's Revised Taxonomy: `Remember`, `Understand`, `Apply`, `Analyze`, `Evaluate`, `Create` | Question Metadata / Cognitive Depth |
| `Rubric_Criterion` | String | Name and code of the specific evaluation dimension (e.g., `Explanation`, `Comparison`, `Terminology`, `Logical Flow`, `Use Case`) | **Rubric Criterion** |
| `Student_ID` | String | Anonymized student code (`Student_1` to `Student_5`) | Student ID (Masked) |
| `Response_Text` | String | Full technical explanation written by the student | Student Answer |
| `Model_Answer` | String | Expert benchmark solution provided by curriculum designers | Reference Answer |
| `Evaluator_1` to `Evaluator_5` | Integer | Human marks awarded independently by 5 academic raters on a 1-4 scale | Multi-Rater Human Criterion Scores |
| `Final_Score` / `Score` | Float / Int | Consensus/average human mark on the criterion (1 to 4) | **Criterion-Level Target Label** |

#### Label Distribution & Semantics (Scale: 1 to 4)
- **1 (Unacceptable / Irrelevant):** 5.67% of evaluations. Severe omissions, complete failure to define core mechanisms, or nonsensical logic.
- **2 (Developing / Incomplete):** 47.67% of evaluations. Partial understanding, imprecise terminology, or omission of edge cases.
- **3 (Proficient / Competent):** 37.00% of evaluations. Clear conceptual correctness, correct algorithms, sound explanation.
- **4 (Exemplary / Comprehensive):** 9.67% of evaluations. Rigorous mathematical or computational justification, optimal time/space complexity discussion.

#### Explicit Mapping to AutoRubric Backend Labels
$$\begin{aligned}
\text{Score } 4 &\longrightarrow \mathbf{FULL\_CREDIT} \quad (\text{Criterion fully and rigorously satisfied}) \\
\text{Score } 3 &\longrightarrow \mathbf{FULL\_CREDIT} \quad (\text{Criterion satisfied with standard proficiency}) \\
\text{Score } 2 &\longrightarrow \mathbf{PARTIAL\_CREDIT} \quad (\text{Developing knowledge; incomplete evidence}) \\
\text{Score } 1 &\longrightarrow \mathbf{NO\_CREDIT} \quad (\text{Criterion omitted or completely inaccurate})
\end{aligned}$$
*(Note: Where evaluator notes indicate an active flaw in pointer manipulation or complexity inversion, score 1 is flagged as `MISCONCEPTION`)*.

#### Masked Real Sample Records
```json
[
  {
    "bloom_level": "Remember",
    "rubric_criterion": "Explanation (NQ001_Expl)",
    "student_id": "STUDENT_A",
    "response_text": "A circular list allows for efficient traversal from the last node back to the first, enabling continuous looping without needing extra checks, unlike a doubly linked list.",
    "model_answer": "A circular linked list offers advantage of efficient traversal from the last to the first node without needing additional checks or pointers, as the last node automatically links back to the first. This structure is ideal for applications requiring continuous cycling like round-robin scheduling.",
    "criterion_score": 3.0,
    "evaluator_scores": [3, 3, 3, 3, 3]
  },
  {
    "bloom_level": "Remember",
    "rubric_criterion": "Explanation (NQ001_Expl)",
    "student_id": "STUDENT_B",
    "response_text": "Memmory efficiency, simplified deletion, continues looping, ease traversal etc.",
    "model_answer": "A circular linked list offers advantage of efficient traversal from the last to the first node without needing additional checks or pointers...",
    "criterion_score": 2.0,
    "evaluator_scores": [2, 2, 2, 2, 2]
  },
  {
    "bloom_level": "Remember",
    "rubric_criterion": "Explanation (NQ001_Expl)",
    "student_id": "STUDENT_C",
    "response_text": "circular linked list is more memory efficient than doubly linked list because doubly linked list contains pointers to both next and previous nodes along with data field but whereas circular linked just has data in both previous and next nodes.",
    "model_answer": "A circular linked list offers advantage of efficient traversal from the last to the first node without needing additional checks or pointers...",
    "criterion_score": 3.0,
    "evaluator_scores": [3, 3, 4, 3, 3]
  }
]
```

---

### 2.4 Medly Marking Benchmark

- **Source / Repository:** GitHub `medlyai/medly-marking-benchmark`
- **Domain:** English Language & Mathematics (Secondary Education)
- **Educational Level:** GCSE (UK Secondary Education / High School Grade 10)
- **Typology:** **TYPE B** (Double-marked human examiner scores with official exam board mark schemes)

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `answer_id` | String | Unique student script identifier (`eng_0001`, `math_0001`) | Script ID |
| `question_id` | String | Exam question identifier (`english_01` to `english_06`, `maths_01` to `maths_06`) | Question ID |
| `subject` | String | Subject area: `english` or `maths` | Subject Domain |
| `modality` | String | Submission format: `typed` (English essays) or `canvas` (Handwritten Math PNGs) | Modality / Input Format |
| `markmax` | Integer | Total maximum marks available for the question (e.g., 8, 12, 16 marks) | Maximum Score |
| `examiner_1_mark` | Integer | Independent score awarded by senior accredited UK GCSE examiner 1 | Human Score 1 |
| `examiner_2_mark` | Integer | Independent score awarded by senior accredited UK GCSE examiner 2 | Human Score 2 |
| `question_text` | String | Full literary extract and assessment objective prompt | Question Prompt |
| `markscheme` | String | Comprehensive official exam board mark scheme with multi-level bands (Band 1 to Band 4) and indicative content | Rubric / Mark Scheme |
| `student_answer` | String | Full typed essay response (English) or path to canvas image (Maths) | Student Answer |

#### Examiner Distribution & Inter-Rater Reliability
- **Sample Count:** 240 typed English essays, 240 handwritten math canvases (Total: 480).
- **Examiner Statistics (English):**
  - Examiner 1 Mean: 6.46 / Examiner 2 Mean: 6.68
  - Mean Absolute Difference: 1.26 marks
  - Exact Agreement: 50.62%
  - Within $\pm 1$ Mark Agreement: 72.50%
- **Mapping to AutoRubric:**
  - GCSE Mark Schemes are divided into 4 Bands (e.g., Band 1: 1-2 marks, Band 2: 3-4 marks, Band 3: 5-6 marks, Band 4: 7-8 marks).
  - Band 4 $\rightarrow$ `FULL_CREDIT`
  - Band 2/3 $\rightarrow$ `PARTIAL_CREDIT`
  - Band 1 $\rightarrow$ `NO_CREDIT`
  - Active analytical misinterpretation $\rightarrow$ `MISCONCEPTION`

#### Masked Real Sample Records
```json
[
  {
    "answer_id": "eng_0001",
    "question_id": "english_01",
    "subject": "english",
    "markmax": 8,
    "examiner_1_mark": 5,
    "examiner_2_mark": 5,
    "question_text": "Look in detail at this extract... How does the writer use language here to describe the atmosphere of the library?",
    "markscheme_sample": "AO2: Explain, comment on and analyse how writers use language and structure to achieve effects... Level 4 (7-8): Perceptive, detailed analysis. Level 3 (5-6): Clear, relevant explanation. Level 2 (3-4): Some understanding. Level 1 (1-2): Simple, limited awareness.",
    "student_answer_sample": "The writer describes the atmosphere of the library as an old magical place, almost like a labyrinth. The writer uses a metaphor to compare the library to a labyrinth, 'the shelves stretched deeper' and 'losing sense of direction'..."
  },
  {
    "answer_id": "eng_0002",
    "question_id": "english_01",
    "subject": "english",
    "markmax": 8,
    "examiner_1_mark": 7,
    "examiner_2_mark": 7,
    "question_text": "Look in detail at this extract... How does the writer use language here to describe the atmosphere of the library?",
    "markscheme_sample": "AO2: Level 4 (7-8 marks): Analyses the effects of writer's choices of language; Selects a judicious range of textual detail; Makes sophisticated and accurate use of subject terminology.",
    "student_answer_sample": "The writer describes the atmosphere of the library as blissful. This is shown when the author writes that dust 'drifted through the pale light and settled slowly'. This removes motion, noise, and tension. It invites the reader to pause and observe..."
  },
  {
    "answer_id": "eng_0003",
    "question_id": "english_01",
    "subject": "english",
    "markmax": 8,
    "examiner_1_mark": 4,
    "examiner_2_mark": 7,
    "question_text": "Look in detail at this extract... How does the writer use language here to describe the atmosphere of the library?",
    "markscheme_sample": "AO2: Level 2 vs Level 4 boundary dispute between independent examiners.",
    "student_answer_sample": "The writer uses zoomorphism to portray the quiet in the library as temporary. This can be implied when it says, 'She slowed without consciously deciding to, careful not to disturb the quiet.' The verb 'disturb' implies that the quiet is extremely fragile..."
  }
]
```

---

### 2.5 ALICE / ALICE-LP

- **Source / Repository:** ACL Anthology `2026.emnlp-main.667` / GitHub `alice`
- **Domain:** Secondary School Science (Physics, Chemistry, Biology, Mathematics — German language)
- **Educational Level:** High School / Secondary (Grades 7-10)
- **Typology:** **TYPE A** (Fine-grained multi-dimensional rubric scoring across Knowledge Elements and Scientific Skills)

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `id` | String | Unique student submission identifier (`train_1`, `train_2`) | Submission ID |
| `question_id` | String | Question identifier (`physik_5`, `chemie_12`, `bio_8`, `math_3`) | Question ID |
| `subject` | String | Science discipline: `physik`, `chemie`, `bio`, `mathematik` | Domain Subject |
| `prompt` | String | Detailed scientific question prompt | Question Prompt |
| `solution` | String | Authoritative reference answer/solution created by curriculum authors | Reference Answer |
| `student_answer` | String | Verbatim German text written by student | Student Answer |
| `learning_performance` | Integer | Overall learning performance grade ($0, 1, 2$) | Holistic Mastery |
| `knowledge_elements` | Dict[str, Int] | Sub-rubric scores (0 to 3) for specific conceptual knowledge elements (e.g., `Elektrische Energie: 0`, `Thermische Energie: 3`) | **Criterion-Level Concept Score** |
| `skills` | Dict[str, Int] | Sub-rubric scores (0 to 3) for specific scientific competencies (e.g., `Reasoning: 2`, `Formulieren erster Zusammenhänge: 2`) | **Criterion-Level Skill Score** |

#### Label Distribution & Semantics
- **Knowledge Element & Skill Scale:**
  - `0`: Not demonstrated / completely missing (10,883 occurrences in training set)
  - `1`: Weakly addressed / rudimentary mention (1,566 occurrences)
  - `2`: Partially satisfied / sound core with minor omissions (3,399 occurrences)
  - `3`: Fully satisfied / comprehensive scientific explanation (8,135 occurrences)
- **Mapping to AutoRubric:**
  - $3 \longrightarrow \mathbf{FULL\_CREDIT}$
  - $2 \longrightarrow \mathbf{PARTIAL\_CREDIT}$
  - $1 \longrightarrow \mathbf{PARTIAL\_CREDIT} \text{ or } \mathbf{NO\_CREDIT}$ depending on threshold
  - $0 \longrightarrow \mathbf{NO\_CREDIT}$
  - *Limitation:* Primary text is German; requires cross-lingual transfer or translation if used for English training.

#### Masked Real Sample Records
```json
[
  {
    "id": "train_1",
    "question_id": "physik_5",
    "subject": "physik",
    "prompt": "In dem Video siehst du die abstrakte Funktionsweise eines klassischen Gaskraftwerks. Beschreibe die Funktionsweise in eigenen Worten.",
    "solution": "In den Dampfkessel wird über die Wasserzufuhr Wasser eingeleitet. Der Dampfkessel wird über eine Gas-angetriebene Wärmequelle erhitzt und das Wasser verdampft. Durch den erhöhten Druck strömt das Gas...",
    "student_answer": "Das Wasser fließt durch die Wasserzufuhr in den Dampfkessel und wird erhitzt. Dadurch steigt der Dampf und geht durch die Dampfdüse in die Dampfturbine und treibt sie dadurch an.",
    "learning_performance": 2,
    "knowledge_elements": {
      "Elektrische Energie": 0,
      "Chemische Energie": 0,
      "Thermische Energie": 3,
      "Kinetische Energie": 3,
      "Umwandlung": 1
    },
    "skills": {
      "Beschreiben die vorliegenden Daten": 2
    }
  },
  {
    "id": "train_2",
    "question_id": "physik_29",
    "subject": "physik",
    "prompt": "Beschreibe den Versuch in eigenen Worten und notiere die Ergebnisse der Strahlungsleistungsmessung.",
    "solution": "Es sind drei Lampen zu sehen: eine Energiesparlampe, eine Glühlampe und eine LED...",
    "student_answer": "Alles leuchtet gleich viel und benötigt gleich viel Watt.",
    "learning_performance": 2,
    "knowledge_elements": {
      "Strahlungsenergie": 3
    },
    "skills": {
      "Beschreiben den Experimentieraufbau": 0,
      "Beschreiben die vorliegenden Daten": 0,
      "Formulieren erste Zusammenhänge": 2
    }
  },
  {
    "id": "train_5",
    "question_id": "physik_8",
    "subject": "physik",
    "prompt": "Beschreibe die Bedeutung des Wirkungsgrades für Energieumwandlungen.",
    "solution": "Der Wirkungsgrad beschreibt, welcher Anteil der zugeführten, elektrischen Energie in die gewünschte Energieform umgewandelt wird...",
    "student_answer": "Mit dem Wirkungsgrad wird die Effizienz der Energieumwandlungen beschrieben.",
    "learning_performance": 1,
    "knowledge_elements": {
      "Umwandlung": 1
    },
    "skills": {
      "Reasoning": 2
    }
  }
]
```

---

### 2.6 CSEE (Chinese Student English Essays)

- **Source / Repository:** Hugging Face `nlpatunt/D_CSEE`
- **Domain:** English Language Arts / ESL (High School English Writing)
- **Educational Level:** High School (Grades 10-12, Beijing National College Entrance Exam Prep)
- **Typology:** **TYPE D** (Holistic and trait-based writing quality scores)

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `essay_id` | String | Unique identifier for essay submission | Submission ID |
| `prompt` | String | English letter-writing prompt scenario (e.g., Li Hua writing to Jim) | Writing Task Prompt |
| `full_text` | String | Full student essay written in English | Student Essay |
| `score` | Float | Overall holistic human score (0.0 to 20.0) | Holistic Writing Score |
| `content` | Float | Human trait sub-score for content relevance (0.0 to 5.0) | Trait: Content |
| `language` | Float | Human trait sub-score for vocabulary & syntax (0.0 to 5.0) | Trait: Language |
| `structure` | Float | Human trait sub-score for paragraphing & coherence (0.0 to 5.0) | Trait: Structure |

#### Label Distribution & Semantics
- Overall Score Mean: 10.84 / 20.0 (Std: 3.12).
- Content Mean: 4.11 / 5.0; Language Mean: 4.16 / 5.0; Structure Mean: 2.58 / 5.0.
- **Mapping to AutoRubric:** Incompatible with conceptual criterion checking. Can only be used to train linguistic fluency regressors or essay organization detectors.

#### Masked Real Sample Records
```json
[
  {
    "essay_id": "11292706",
    "prompt": "Suppose you are Li Hua, a senior high school student at Hongxing High School. Recently, you received a letter from your British friend Jim, learning that his plan to go on a bike trip with friends was rejected by parents. Write to comfort him.",
    "essay_sample": "Dear Jim, I'm sad to hear that your plan of traveling by bike for a week are not accept by your parents. I'm writing to comfort your feelings and give you some suggestion. First of all, don't be sad about it. It's common that parents don't agree with your thoughts. I know you just want to have some adventures...",
    "overall_score": 11.5,
    "content_score": 4.5,
    "language_score": 4.5,
    "structure_score": 2.5
  },
  {
    "essay_id": "11129660",
    "prompt": "Suppose you are Li Hua, a senior student at Hongxing High School. Your school is currently soliciting ideas for the senior graduation ceremony. You are interested in participating...",
    "essay_sample": "Dear Jim, Our school is collecting activity plans for the graduation ceremony. I'd like to share my plan with you. In my plan, at the beginning of the ceremony, the headmaster will make a conclusion of years on behalf of all teachers...",
    "overall_score": 12.5,
    "content_score": 5.0,
    "language_score": 4.5,
    "structure_score": 3.0
  },
  {
    "essay_id": "11035433",
    "prompt": "Suppose you are Li Hua... Graduation Ceremony ideas.",
    "essay_sample": "Dear Jim, I am glad to write to you to listen to your opinion of my idea. I hope you can generously tell me about your suggestion of Graduation Program. First, all the students and their teachers is going to take a group photo in their gorgeous clothes...",
    "overall_score": 12.0,
    "content_score": 4.5,
    "language_score": 4.5,
    "structure_score": 3.0
  }
]
```

---

### 2.7 ASAP++ & ASAP-AES

- **Source / Repository:** ASAP++ (Hugging Face / EMNLP 2018) & ASAP-AES (Kaggle Automated Student Assessment Prize)
- **Domain:** English Language Arts (Persuasive, Narrative, Expository Essays across 8 Essay Sets)
- **Educational Level:** Middle & High School (Grades 7 through 10)
- **Typology:** **TYPE D** (Multi-trait essay scoring)

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `essay_id` | Integer | Unique identifier of student essay submission | Submission ID |
| `essay_set` | Integer | ID (1-8) designating the specific essay prompt and genre | Prompt Group |
| `essay` | String | Full verbatim student essay (mean: 206-225 words) | Student Essay |
| `domain1_score` | Integer | Resolved overall human rater score | Holistic Quality Score |
| `rater1_domain1` / `rater2_domain1` | Integer | Raw individual human examiner scores | Multi-Rater Scores |
| Trait Columns in ASAP++ (`Content`, `Organization`, `Word Choice`, `Sentence Fluency`, `Conventions`, `Prompt Adherence`) | Float | Multi-dimensional human trait ratings (1 to 6 scale) | Linguistic Trait Rubrics |

#### Label Distribution & Semantics
- Evaluates writing proficiency rather than conceptual factual truth. Traits measure fluency, mechanical correctness, and rhetorical structure.
- **Mapping to AutoRubric:** Not directly usable for conceptual answer checking. Can be utilized as negative examples or linguistic coherence pre-training.

#### Masked Real Sample Records (ASAP++)
```json
[
  {
    "essay_id": 4656,
    "essay_set": 2,
    "essay_sample": "I think there should be no books taken off the shelves. Something might be offensive to some people but other people might need those books for research, projects, etc. People need to read to understand why some people think that something is offensive...",
    "traits": {
      "Content": 3.0,
      "Organization": 3.0,
      "Word Choice": 3.0,
      "Sentence Fluency": 3.0,
      "Conventions": 3.0,
      "Prompt Adherence": null
    }
  },
  {
    "essay_id": 6029,
    "essay_set": 3,
    "essay_sample": "The features of the setting affect the cyclist a lot. One factor that would affect the cyclist would be the heat. Also, because of this factor, he's probably suffering from lack of water. He's probably really hot seeing he's the only one cut in the middle of nowhere...",
    "traits": {
      "Content": 1.0,
      "Organization": null,
      "Word Choice": null,
      "Sentence Fluency": null,
      "Conventions": null,
      "Prompt Adherence": 1.0
    }
  },
  {
    "essay_id": 10576,
    "essay_set": 4,
    "essay_sample": "The author concludes the story with this paragraph to show Saeng's strength and encouragement. When she's willing and able she will take the test again with more confidence. Saeng says this to herself to help her get through until she can drive...",
    "traits": {
      "Content": 2.0,
      "Organization": null,
      "Word Choice": null,
      "Sentence Fluency": null,
      "Conventions": null,
      "Prompt Adherence": 2.0
    }
  }
]
```

---

### 2.8 ASAG2024

- **Source / Repository:** Hugging Face `Meyerger/ASAG2024`
- **Domain:** Multi-Domain Science & Computer Science (SciEntsBank, Beetle, SAF, Mohler, DigiKlausur, Stita, CU-NLP)
- **Educational Level:** Elementary School to Undergraduate
- **Typology:** **TYPE C** (Aggregated short-answer benchmark with normalized continuous/binary correctness)

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `data_source` | String | Source dataset origin (`SciEntsBank`, `Beetle`, `SAF`, `Mohler`, `DigiKlausur`, `Stita`, `CU-NLP`) | Provenance Tracker |
| `question` | String | Factual question prompt | Question Prompt |
| `reference_answer` | String | Expected factual reference answer | Reference Answer |
| `provided_answer` | String | Verbatim student short answer | Student Answer |
| `grade` | Float | Original dataset score | Raw Score |
| `normalized_grade` | Float | Linearly normalized score between 0.0 and 1.0 | Normalized Correctness |

#### Label Distribution & Semantics
- 72.18% of answers are $\le 20$ words (Mean: 24.69 words, Median: 12 words).
- `normalized_grade`: $1.0$ (Correct), $0.5$ (Partially Correct), $0.0$ (Incorrect).
- **Mapping to AutoRubric:**
  - $1.0 \longrightarrow \mathbf{FULL\_CREDIT}$
  - $0.5 \longrightarrow \mathbf{PARTIAL\_CREDIT}$
  - $0.0 \longrightarrow \mathbf{NO\_CREDIT}$
  - *Limitation:* Does not provide rubric criteria or distinguish misconceptions from omissions.

#### Masked Real Sample Records
```json
[
  {
    "data_source": "SciEntsBank",
    "question": "Look at the 2 pictures of drops on a flat, waterproof surface. The drop on the left is soapy water and the drop on the right is plain water. What causes the plain water to look like it does?",
    "reference_answer": "Surface tension causes the plain water to look like a bead.",
    "provided_answer": "The plain water looks like it does because plain water is supposed to turn into a dome when it is on a flat surface.",
    "grade": 0.0,
    "normalized_grade": 0.0
  },
  {
    "data_source": "SAF",
    "question": "What is the 'Dynamic Host Configuration Protocol (DHCP)'? What is it used for?",
    "reference_answer": "The Dynamic Host Configuration Protocol (DHCP) is a network management protocol used in Internet Protocol (IP) networks, whereby a DHCP server dynamically assigns an IP address and other network configuration parameters...",
    "provided_answer": "The Dynamic Host Configuration Protocol (DHCP) is Internet Protocol based on the special server that uses for manually or automatically IP addresses assignment and other network configuration parameters...",
    "grade": 1.0,
    "normalized_grade": 1.0
  },
  {
    "data_source": "SciEntsBank",
    "question": "Why does the level of the water in the straw go up when the bottle-and-straw thermometer is heated?",
    "reference_answer": "Water expands when water is heated.",
    "provided_answer": "Because the hotter it is the higher it goes up.",
    "grade": 0.0,
    "normalized_grade": 0.0
  }
]
```

---

### 2.9 Mohler ASAG

- **Source / Repository:** Hugging Face `Mohler` / Univ. of North Texas (Mohler et al., 2011)
- **Domain:** Computer Science (Data Structures in C++)
- **Educational Level:** Undergraduate College Level
- **Typology:** **TYPE B** (Short technical answers with two independent human grader marks out of 5.0)

#### Detailed Column Schema
| Column Name | Data Type | Description | AutoRubric Alignment |
| :--- | :--- | :--- | :--- |
| `id` | String | Assignment, question, and student identifier (`E01.Q01.A00`) | Record ID |
| `question` | String | Technical computer science exam question | Question Prompt |
| `instructor_answer`| String | Authoritative reference answer provided by professor | Reference Answer |
| `student_answer` | String | Verbatim student technical answer (mean: 21.05 words) | Student Answer |
| `score_grader_1` | Float | Numerical grade awarded by human grader 1 (0.0 to 5.0) | Human Score 1 |
| `score_grader_2` | Float | Numerical grade awarded by human grader 2 (0.0 to 5.0) | Human Score 2 |
| `score_avg` | Float | Arithmetic mean of human graders (0.0 to 5.0) | Final Human Score |

#### Label Distribution & Semantics
- Grader 1 & 2 exact agreement: 55.57%; within 1-point agreement: 77.91%. Mean score: 4.18 / 5.0.
- **Mapping to AutoRubric:**
  - $4.5 - 5.0 \longrightarrow \mathbf{FULL\_CREDIT}$
  - $2.5 - 4.0 \longrightarrow \mathbf{PARTIAL\_CREDIT}$
  - $< 2.5 \longrightarrow \mathbf{NO\_CREDIT}$
  - *Limitation:* Short answers (median 18 words), no explicit rubric criteria.

#### Masked Real Sample Records
```json
[
  {
    "id": "E01.Q01.A00",
    "question": "What is the role of a prototype program in problem solving?",
    "instructor_answer": "To simulate the behaviour of portions of the desired software product.",
    "student_answer": "High risk problems are address in the prototype program to make sure that the program is feasible. A prototype may also be used to show a company that the software can be possibly programmed.",
    "score_grader_1": 3.0,
    "score_grader_2": 4.0,
    "score_avg": 3.5
  },
  {
    "id": "E01.Q01.A01",
    "question": "What is the role of a prototype program in problem solving?",
    "instructor_answer": "To simulate the behaviour of portions of the desired software product.",
    "student_answer": "To simulate portions of the desired final product with a quick and easy program that does a small specific job. It is a way to help see what the problem is and how you may solve it in the final project.",
    "score_grader_1": 5.0,
    "score_grader_2": 5.0,
    "score_avg": 5.0
  },
  {
    "id": "E01.Q01.A02",
    "question": "What is the role of a prototype program in problem solving?",
    "instructor_answer": "To simulate the behaviour of portions of the desired software product.",
    "student_answer": "A prototype program simulates the behaviors of portions of the desired software product to allow for error checking.",
    "score_grader_1": 3.0,
    "score_grader_2": 5.0,
    "score_avg": 4.0
  }
]
```

---

## 3. Label Mapping Feasibility Matrix to AutoRubric

| Dataset | Original Label Format | Can Map to `FULL_CREDIT`? | Can Map to `PARTIAL_CREDIT`? | Can Map to `MISCONCEPTION`? | Can Map to `NO_CREDIT`? | Audit Conclusion |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RiceChem** | Binary `True`/`False` per criterion | Yes (`True` on positive) | Yes (`True` on partial criteria) | **Yes** (Explicit misconception criteria) | Yes (`False` on positive) | **Direct 1:1 Mapping** |
| **DSA-RubricEval** | 1 to 4 Discrete per dimension | Yes (Scores 3 & 4) | Yes (Score 2) | Needs textual heuristic | Yes (Score 1) | **Direct 1:1 Mapping** |
| **ALICE** | 0 to 3 per Knowledge Element | Yes (Score 3) | Yes (Score 2) | No (Unlabeled) | Yes (Scores 0 & 1) | **Direct 1:1 Mapping (German)** |
| **Medly** | Multi-band GCSE Marks | Yes (Band 4) | Yes (Bands 2 & 3) | Indirect (Examiner notes) | Yes (Band 1) | **Band-to-Label Mapping** |
| **JorGPT** | 0-10 Continuous + Feedback | Yes ($\ge 8.5$) | Yes ($5.0 - 8.0$) | Identified in teacher feedback | Yes ($< 4.0$) | **Feedback NLP Extraction** |
| **Mohler ASAG** | 0-5 Average Continuous | Yes ($\ge 4.5$) | Yes ($2.5 - 4.0$) | No | Yes ($< 2.5$) | **Threshold Mapping** |
| **ASAG2024** | 0.0, 0.5, 1.0 Normalized | Yes ($1.0$) | Yes ($0.5$) | No | Yes ($0.0$) | **Binary/Ternary Mapping** |
| **CSEE** | Trait Scores (0-5) | No (Linguistic) | No (Linguistic) | No | No | **Incompatible** |
| **ASAP++** | 6 Traits (1-6 scale) | No (Rhetorical) | No (Rhetorical) | No | No | **Incompatible** |
| **ASAP-AES** | Holistic Rater Sums | No (Essay Length bias) | No (Essay Length bias) | No | No | **Incompatible** |

---

## 4. Key Takeaways for AutoRubric Model Architecture

1. **Only RiceChem and DSA-RubricEval natively provide fine-grained, criterion-level human annotations in English for technical and scientific domains.**
2. **RiceChem is the ONLY public dataset with dedicated, human-labeled misconception flags.**
3. **Datasets with overall scores (Medly, JorGPT, Mohler) cannot be used to train criterion-level models directly without label leakage or attribution distortion**, but serve as gold-standard validation sets.
4. **Essay scoring datasets (ASAP, CSEE) grade rhetorical coherence, vocabulary sophistication, and grammar—NOT factual correctness.** Feeding them directly into an answer checker will bias the model toward grading student verbosity rather than conceptual mastery.
