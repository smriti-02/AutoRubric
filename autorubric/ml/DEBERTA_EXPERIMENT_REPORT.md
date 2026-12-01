# AutoRubric ML Report: Training & Integrating `microsoft/deberta-v3-base`

**Branch:** `feature/deberta-v3-training` (from `feature/ml-dataset-audit` @ `12f1063`)  
**Model:** `microsoft/deberta-v3-base` (~184M parameters, SentencePiece tokenizer)  
**Training Hardware:** Google Colab NVIDIA Tesla T4 (`14.56 GB` VRAM)  
**Random Seed:** `42`

---

## 1. Plain-English Overview: What We Built & Why

AutoRubric grades student answers in 6 stages (`Extraction -> Segmentation -> Retrieval -> Evaluation -> Audit -> Annotation`). Previously, the **Evaluation** stage ([classifier.py](file:///d:/projects/capstone-1/AutoRubric/autorubric/backend/src/autorubric/evaluator/classifier.py)) only had a keyword-matching **`mock`** mode because no trained model weights existed.

Our goal was to train a real transformer model (**`microsoft/deberta-v3-base`**) that reads two pieces of text together:
- **`text_a`:** The teacher’s question + rubric criterion (plus reference answer when available)
- **`text_b`:** The student’s answer

...and predicts one of 4 labels: `FULL_CREDIT`, `PARTIAL_CREDIT`, `MISCONCEPTION`, or `NO_CREDIT`.

```mermaid
flowchart LR
    A["Rubric Criterion + Prompt (text_a)"] --> C["DeBERTa-v3-base Tokenizer (max_length=512, only_first)"]
    B["Student Answer (text_b)"] --> C
    C --> D["DeBERTa-v3-base Sequence Classifier"]
    D --> E["4-Class Prediction + Confidence"]
    E --> F["FULL_CREDIT / PARTIAL_CREDIT / MISCONCEPTION / NO_CREDIT"]
```

---

## 2. Dataset & Leakage-Free Split

The canonical dataset in `autorubric/ml/dataset_audit/submission/` contains **5,745** usable training pairs and **1,509** held-out test pairs.

In the original `train_classifier.py` (`12f1063`), validation was accidentally pointed at the `1,509` held-out test rows. To prevent test-set leakage, we created [create_val_split.py](file:///d:/projects/capstone-1/AutoRubric/autorubric/ml/create_val_split.py) and generated a deterministic 85/15 split ([train_val_split_seed42.json](file:///d:/projects/capstone-1/AutoRubric/autorubric/ml/data/train_val_split_seed42.json)) grouped by `response_id` and stratified by `(dataset_source, question_id, has_misconception, has_partial)`.

```mermaid
flowchart TD
    P["Canonical Training Pool (5,745 pairs: 5,520 RiceChem Q1-Q3 + 225 DSA NQ1-NQ9)"] --> S["Grouped Stratified Split (by response_id, seed=42)"]
    S --> TR["Train Split: 4,864 pairs (672 responses)"]
    S --> VA["Validation Split: 881 pairs (123 responses)"]
    TE["Held-Out Test Set: 1,509 pairs (1,434 RiceChem Q4 + 75 DSA NQ10-NQ12)"] -->|"Isolated until final eval"| EV["One-Time Final Evaluation"]
```

| Partition | Total Pairs | Unique Responses | `FULL_CREDIT` | `NO_CREDIT` | `PARTIAL_CREDIT` | `MISCONCEPTION` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Train** | 4,864 | 672 | 2,250 (46.3%) | 2,417 (49.7%) | 171 (3.5%) | 26 (0.5%) |
| **Validation** | 881 | 123 | 430 (48.8%) | 412 (46.8%) | 34 (3.9%) | 5 (0.6%) |
| **Held-Out Test** | 1,509 | 254 | 1,234 (81.8%) | 232 (15.4%) | 43 (2.8%) | 0 (0.0%) |

---

## 3. Engineering Fixes & Step-by-Step Lessons for Teammates

If another team member runs **RoBERTa** or another transformer on this codebase, here are the exact issues we found and solved:

```mermaid
flowchart TD
    I1["Issue 1: Test-set leakage in train_classifier.py"] --> F1["Use --split_file (train_val_split_seed42.json); isolate test for --eval_only"]
    I2["Issue 2: DeBERTa-v3 missing tokenizer deps"] --> F2["Add sentencepiece & protobuf to requirements.txt"]
    I3["Issue 3: Silent truncation & only_first crash when text_b > 509 tokens"] --> F3["Use only_first + longest_first fallback and log truncation stats"]
    I4["Issue 4: Model loads in Half (fp16), crashing GradScaler & CrossEntropyLoss"] --> F4["Cast model.float() and logits.float() so weights stay FP32"]
    I5["Issue 5: T4 OOM at bs=8 FP32 & slow 10 min/epoch"] --> F5["Use bs=4 + grad_accum_steps=2 + --fp16 (~4.8 min/epoch)"]
```

1. **Fair Shared Validation Split:** Anyone training RoBERTa should pass `--split_file autorubric/ml/data/train_val_split_seed42.json` so both models are compared on the exact same `881` validation examples.
2. **Never Silently Truncate Student Answers:** Using `truncation="only_first"` trims long prompts/reference solutions (`text_a`) before touching student answers (`text_b`). When `text_b` alone exceeded the `512`-token budget (14 rows in train), `only_first` raised an exception, so we automatically fall back to `longest_first` for those rows and log all counts.
3. **Why `.float()` + `--fp16` Fixed Colab:** `microsoft/deberta-v3-base` loaded in `float16` by default in Colab’s `transformers`. Casting `.float()` on load keeps model weights in `float32` (required by `GradScaler`), while `--fp16` uses T4 Tensor Cores for forward/backward passes, cutting epoch time from **~595s (FP32)** down to **~286s (FP16)**.

---

## 4. Token Length & Truncation Statistics (`max_length = 512`)

Measured with `microsoft/deberta-v3-base`’s SentencePiece tokenizer:

| Split | N | Median Pair Tokens | 95th Pct | Max Tokens | Total Truncated | `text_a` Trimmed | Student Answer (`text_b`) Trimmed |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Train** | 4,864 | 329.0 | 475.8 | 1,463 | 157 (3.23%) | 157 | 14 (0.29%) |
| **Validation** | 881 | 330.0 | 520.0 | 1,247 | 45 (5.11%) | 45 | 0 (0.00%) |
| **Held-Out Test** | 1,509 | 143.0 | 214.6 | 663 | 26 (1.72%) | 26 | 0 (0.00%) |

---

## 5. Experiments & Results (Validation Split, N = 881)

We compared 5 DeBERTa-v3-base configurations against the Majority Class and TF-IDF + Logistic Regression baselines, selecting the winner strictly by **Validation Macro-F1**:

| Run / Model | Class Weights | LR | Eff. BS | WD | Precision | Best Ep | Val Acc | Val Macro-F1 | Time (s) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Majority (`NO_CREDIT`) | — | — | — | — | CPU | — | 0.4677 | 0.1593 | <1 |
| TF-IDF + Balanced LogReg | `balanced` | — | — | — | CPU | — | 0.6742 | 0.5718 | <2 |
| **DeBERTa-v3-base (`exp2` — Winner)** | **`none`** | **`2e-5`** | **8** | **0.01** | **FP16** | **3** | **0.7923** | **0.5136** | **1,154.4** |
| DeBERTa-v3-base (`exp4`) | `inverse_freq` | `1e-5` | 8 | 0.05 | FP16 | 4 | 0.7696 | 0.5088 | 1,179.4 |
| DeBERTa-v3-base (`exp3`) | `sqrt_inverse` | `2e-5` | 8 | 0.01 | FP16 | 3 | 0.7650 | 0.5045 | 1,168.2 |
| DeBERTa-v3-base (`exp5`) | `inverse_freq` | `3e-5` | 16 | 0.01 | FP16 | 3 | 0.7605 | 0.5022 | 1,081.4 |
| DeBERTa-v3-base (`exp1`) | `inverse_freq` | `2e-5` | 8 | 0.01 | FP32 | 4 | 0.7491 | 0.4909 | 2,415.7 |

### Winning Run (`exp2`) Epoch-by-Epoch Loss & Validation History
| Epoch | Train Loss | Val Loss | Val Accuracy | Val Macro-F1 | Val Weighted-F1 | Epoch Time (s) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | 0.8480 | 0.6367 | 0.7094 | 0.4683 | 0.7061 | 287.16 |
| 2 | 0.5946 | 0.5597 | 0.7423 | 0.3922 | 0.7276 | 284.94 |
| **3** | **0.4886** | **0.5237** | **0.7923** | **0.5136** | **0.7882** | **285.77** |
| 4 | 0.4130 | 0.5723 | 0.7673 | 0.5006 | 0.7634 | 288.08 |

### Winning Run (`exp2`) Validation Per-Class Metrics & Confusion Matrix
| Class | Precision | Recall | F1 | Support |
| :--- | :---: | :---: | :---: | :---: |
| `FULL_CREDIT` | 0.8135 | 0.8116 | 0.8126 | 430 |
| `PARTIAL_CREDIT` | 0.5200 | 0.3824 | 0.4407 | 34 |
| `MISCONCEPTION` | 0.0000 | 0.0000 | 0.0000 | 5 |
| `NO_CREDIT` | 0.7869 | 0.8155 | 0.8010 | 412 |

Confusion Matrix (rows = true, cols = predicted `[FULL, PARTIAL, MISCONCEPTION, NO]`):
```text
[[349,  10,   0,  71],
 [  6,  13,   0,  15],
 [  0,   0,   0,   5],
 [ 74,   2,   0, 336]]
```

---

## 6. One-Time Held-Out Test Evaluation (N = 1,509)

Evaluated **once** on the untouched test set (`ricechem_test.csv` Q4 + `dsa_rubriceval.csv` NQ010–NQ012):

| Metric / Class | Precision | Recall | F1 | Support |
| :--- | :---: | :---: | :---: | :---: |
| `FULL_CREDIT` | 0.5357 | 0.0365 | 0.0683 | 1,234 |
| `PARTIAL_CREDIT` | 0.4000 | 0.1395 | 0.2069 | 43 |
| `MISCONCEPTION` | 0.0000 | 0.0000 | 0.0000 | 0 |
| `NO_CREDIT` | 0.1596 | 0.9698 | 0.2741 | 232 |
| **Overall** | **Accuracy: 0.1829** | **Macro-F1: 0.1831** | **Weighted-F1: 0.1039** | **1,509** |

Confusion Matrix (rows = true, cols = predicted `[FULL, PARTIAL, MISCONCEPTION, NO]`):
```text
[[  45,    4,    0, 1185],
 [  37,    6,    0,    0],
 [   0,    0,    0,    0],
 [   2,    5,    0,  225]]
```

---

## 7. Error Analysis, Limitations & Recommended Next Steps

1. **Leave-One-Question-Out (LOQO) Collapse on RiceChem Q4:**
   - Out of `1,233` test errors, **`1,185` (96.1%)** are `FULL_CREDIT -> NO_CREDIT` on unseen **RiceChem Q4** (*Law of Multiple Proportions*), predicted with `0.96–0.98` confidence.
   - Because RiceChem only has **3 training questions (Q1–Q3)**, DeBERTa-v3-base learned strong **in-question** grading (`79.23%` val accuracy, `0.81` F1 on `FULL_CREDIT` and `NO_CREDIT`) but overfit to Q1–Q3 topic cues and defaulted to `NO_CREDIT` on an unseen chemistry topic.
2. **Severe `MISCONCEPTION` Data Scarcity:**
   - Only `26` training examples (all in RiceChem Q1) and `5` validation examples exist (`0` in test). Heavy inverse-frequency weighting (`46.8×`) hurt overall Macro-F1 (`0.4909` vs. `0.5136` unweighted) without recovering `MISCONCEPTION`.
3. **DSA-RubricEval `PARTIAL_CREDIT` Boundary:**
   - `37` of `43` `PARTIAL_CREDIT` test errors were predicted as `FULL_CREDIT` on DSA-RubricEval (`NQ010–NQ012`), reflecting subtle ordinal rubric boundaries between Score 2 and Score 3–4.
4. **Next Steps for the Team:**
   - **NLI-Pretrained Initialization & Question-Agnostic Formatting:** Initialize from an NLI-pretrained checkpoint (e.g. `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`) and format inputs as `"The student answer satisfies: <criterion>"` rather than raw question IDs/boilerplate so the model transfers zero-shot to unseen questions.
   - **Expand Question & Misconception Coverage:** Add more distinct questions beyond RiceChem Q1–Q4 and collect explicit `MISCONCEPTION` annotations across subjects.

---

## 8. How This Integrates Into AutoRubric (For Teammates)

```mermaid
flowchart LR
    ENV[".env: EVALUATOR_BACKEND=cpu & EVALUATOR_MAX_LENGTH=512"] --> CLS["autorubric/backend/src/autorubric/evaluator/classifier.py"]
    CKPT["autorubric/ml/checkpoint/ (model.safetensors + tokenizer + label_map.json)"] --> CLS
    CLS --> API["FastAPI Grading Pipeline (Stage P4)"]
```

- **Checkpoint Location:** `autorubric/ml/checkpoint/` (`model.safetensors` is `737 MB` and gitignored; copy it locally from Google Drive when deploying).
- **Backend Update:** [classifier.py](file:///d:/projects/capstone-1/AutoRubric/autorubric/backend/src/autorubric/evaluator/classifier.py) now reads `EVALUATOR_MAX_LENGTH` (defaulting to `512` instead of `128`) and casts `logits.float()`.
- **Reproduce / Verify Locally:**
  ```bash
  # 1. Validate canonical dataset integrity (100% pass)
  python autorubric/ml/dataset_audit/submission/validate_submission.py

  # 2. Run fast CPU smoke test on the shared split
  python autorubric/ml/train_classifier.py --smoke

  # 3. Re-run Colab training (GPU)
  # Open autorubric/ml/notebooks/train_colab.ipynb on Google Colab (T4 GPU)
  ```
