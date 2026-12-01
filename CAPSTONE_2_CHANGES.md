# Capstone 2 Changes — DeBERTa-v3-base Training & Integration

A simple, running log of every change made on branch `feature/deberta-v3-training` (branched from `feature/ml-dataset-audit` at commit `12f1063`) and why each change was needed.

---

## What Is the Goal?

AutoRubric needs a real AI model that reads two pieces of text together:
- **What the teacher is grading for (`text_a`):** Question + rubric criterion (and reference answer when available)
- **What the student wrote (`text_b`):** Student's answer

...and predicts one of 4 labels: `FULL_CREDIT`, `PARTIAL_CREDIT`, `MISCONCEPTION`, or `NO_CREDIT`.

Until now, the backend only had a keyword-matching `mock` mode, and the training script had no real validation split (it was accidentally validating on the held-out test set). Our goal is to train **`microsoft/deberta-v3-base`** fairly on Google Colab (T4 GPU), evaluate it once on the 1,509 held-out test examples, and plug the winning model into AutoRubric's backend.

---

## Phase 0: Branch & Dataset Verification (Done)
- Switched from `feature/apple-ui-glassmorphism-redesign` to `feature/ml-dataset-audit` (`12f1063`), and created a clean working branch `feature/deberta-v3-training`.
- Verified the canonical dataset with `autorubric/ml/dataset_audit/submission/validate_submission.py`:
  - **5,745** usable training examples (`5,520` RiceChem + `225` DSA-RubricEval)
  - **1,509** usable held-out test examples (`1,434` RiceChem + `75` DSA-RubricEval)
  - Zero overlap/leakage, and all canonical CSVs remain untouched.

---

## Phase 1: Fixing the Training Pipeline & Creating a Fair Validation Split (Done)

### 1. Created a Fair Train/Validation Split
- **Files added:** `autorubric/ml/create_val_split.py`, `autorubric/ml/data/train_val_split_seed42.json`
- **Why:** Previously, `train_classifier.py` evaluated on the 1,509 held-out test examples during training. Using the test set to tune settings or pick checkpoints causes data leakage.
- **What we did:** Carved an 85/15 split strictly out of the 5,745 training examples, grouped by `response_id` (so criteria from the same student answer never appear in both train and val) and stratified so rare classes (`MISCONCEPTION` with 31 examples, `PARTIAL_CREDIT` with 205) appear in both splits:
  - **Train:** `4,864` examples (`672` responses)
  - **Validation:** `881` examples (`123` responses)
  - **Held-out Test:** `1,509` examples (untouched until final evaluation)

### 2. Added DeBERTa-v3 Tokenizer Dependencies
- **File updated:** `autorubric/ml/requirements.txt`
- **Why:** Unlike RoBERTa, `microsoft/deberta-v3-base` uses a SentencePiece tokenizer, which requires `sentencepiece` and `protobuf`.

### 3. Upgraded `autorubric/ml/train_classifier.py`
- **Why & What changed:**
  - **Removed hardcoded `H:\AutoRubric\...` paths** so the script works on both Windows and Google Colab (Linux).
  - **Enforced `--split_file`** so training/validation never touches the 1,509 held-out test set.
  - **Stopped silent truncation:** Switched to `truncation="only_first"` (trims long prompts/reference text in `text_a` first so student answers in `text_b` are preserved) and logs exact truncation counts and percentages.
  - **Added experiment flags:** `--weight_decay`, `--class_weights` (`inverse_freq`, `sqrt_inverse`, `none`), `--fp16` (for T4 GPU speed), `--grad_accum_steps`, and `--eval_only` + `--save_errors_csv` (for one-time final test evaluation).
  - **Saved full deliverables:** Logs per-epoch train/val loss, accuracy, macro-F1, per-class precision/recall/F1/support, confusion matrix, GPU specs, and training time into `training_metrics.json`.

### 4. Updated Colab Training Notebook
- **File updated:** `autorubric/ml/notebooks/train_colab.ipynb`
- **What it does:** Clones `feature/deberta-v3-training` on a Colab T4 GPU, installs dependencies, runs 5 controlled DeBERTa-v3-base experiments (testing class weights, learning rate, batch size, epochs, and weight decay), picks the best run by **Validation Macro-F1**, and evaluates it once on the 1,509 held-out test examples.

### 5. Local Sanity Check (`--smoke`)
- Ran `python autorubric/ml/train_classifier.py --smoke` locally:
  - Majority Baseline (`NO_CREDIT`): Accuracy = `0.4677`, Macro-F1 = `0.1593`
  - TF-IDF + Logistic Regression Baseline: Accuracy = `0.6788`, Macro-F1 = `0.5749` (our benchmark to beat with DeBERTa-v3-base).

---

## Upcoming Phases
- **Phase 2:** Run the 5 experiments on Google Colab T4 GPU and select the best checkpoint by Validation Macro-F1.
- **Phase 3:** Run one-time evaluation on the 1,509 held-out test examples and export error cases.
- **Phase 4:** Plug the trained checkpoint into `autorubric/backend/src/autorubric/evaluator/classifier.py` (replacing `mock` mode).
- **Phase 5:** Write the final experiment & error analysis report.
