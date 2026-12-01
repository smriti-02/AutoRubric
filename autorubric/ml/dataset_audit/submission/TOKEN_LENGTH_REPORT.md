# AutoRubric Token Length & Context Window Feasibility Report

**Tokenizer:** `roberta-base` (Byte-Level Byte-Pair Encoding, Vocabulary: 50,265 tokens)
**Encoding Syntax:** Official sequence-pair encoding `tok.encode(text_a, text_b)`
**Standard Context Window Boundaries:** 384 tokens and 512 tokens (RoBERTa maximum)

## 1. Empirical Token Length Distribution Summary

| Dataset / Sequence | Total Records | Median Tokens | 95th Percentile | Max Tokens | Exceeding 384 (%) | Exceeding 512 (%) | Feasibility Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RiceChem Train (Sequence Pair: text_a + text_b)** | 7076 | 350.0 | 489.0 | 770 | 2238 (31.6%) | 191 (2.7%) | TRUNCATION REQUIRED (2.7% > 512) |
| **RiceChem Test Q4 (Sequence Pair: text_a + text_b)** | 1800 | 150.0 | 206.0 | 295 | 0 (0.0%) | 0 (0.0%) | 100% FEASIBLE (No truncation) |
| **DSA-RubricEval (Sequence Pair: text_a + text_b)** | 300 | 768.0 | 2323.0 | 2724 | 250 (83.3%) | 225 (75.0%) | TRUNCATION REQUIRED (75.0% > 512) |
| **Medly English Essays (Raw Student Essay text)** | 240 | 290.0 | 733.5 | 1581 | 82 (34.2%) | 52 (21.7%) | TRUNCATION REQUIRED (21.7% > 512) |
| **Medly English Full Input (Markscheme + Student Essay)** | 240 | 2289.5 | 3203.2 | 3494 | 238 (99.2%) | 235 (97.9%) | TRUNCATION REQUIRED (97.9% > 512) |

---

## 2. Dynamic Architectural Findings

### 1. Primary Training Set (`ricechem_train.csv`):
- Total sequence pairs: **7076**.
- Sequence pair length: Median = **350.0 tokens**, 95th percentile = **489.0 tokens**, Max = **770 tokens**.
- Records exceeding 384 tokens: **2238** (31.63%).
- Records exceeding 512 tokens: **191** (2.70%).
- Student responses alone (`text_b`): Median = **166.0 tokens**, Max = **611 tokens**.

### 2. Primary Test Set (`ricechem_test.csv` - Held-Out Question Q4):
- Total sequence pairs: **1800**.
- Sequence pair length: Median = **150.0 tokens**, 95th percentile = **206.0 tokens**, Max = **295 tokens**.
- Records exceeding 384 tokens: **0** (0.00%).
- Records exceeding 512 tokens: **0** (0.00%).
- **Finding:** 100% of RiceChem Q4 test records fit comfortably within 384 tokens with zero truncation.

### 3. DSA-RubricEval (`dsa_rubriceval.csv`):
- Total sequence pairs: **300**.
- Student responses alone (`text_b`): Median = **103.5 tokens**, Max = **761 tokens**.
- Full pair (`text_a` + `text_b`): Median = **768.0 tokens**, 95th percentile = **2323.0 tokens**, Max = **2724 tokens**.
- Records exceeding 512 tokens: **225** (75.00%).
- **Finding:** Because `text_a` includes full algorithmic reference solutions (`model_answer`), 75.0% of full pairs exceed 512 tokens. Student explanations themselves are compact (103.5 tokens median).

### 4. Medly English Benchmark (`medly_english_benchmark.csv`):
- Total student essays: **240**.
- Raw essay length: Median = **290.0 tokens**, 95th percentile = **733.5 tokens**, Max = **1581 tokens**.
- Essays exceeding 512 tokens: **52** (21.67%).
- Full sequence pair with multi-band markscheme: Median = **2289.5 tokens**, 235 (97.92%) exceed 512 tokens.

---

## 3. Production Truncation & Chunking Strategy

To prevent arbitrary text loss during model training and inference:

1. **RiceChem Strategy:**
   - 97.15% of records fit within 512 tokens without any truncation.
   - For the 2.70% (191 rows) exceeding 512 tokens: truncate the introductory scientific context in `text_a` rather than the student response (`text_b`), ensuring student reasoning is never truncated.

2. **DSA-RubricEval Strategy:**
   - The student answers are short (median 103.5 tokens), but `model_answer` in `text_a` can be lengthy.
   - Strategy: Truncate reference model answer background details or encode rubric criterion directly against the student answer while retrieving relevant reference snippets.

3. **Medly English Essay Strategy (Long Document Evaluation):**
   - Up to 21.7% of student essays and 97.9% of full markscheme-essay pairs exceed 512 tokens.
   - **Strict Prohibition:** Naive head/tail truncation would discard essay conclusions in final paragraphs, corrupting holistic grading.
   - **Mandatory Approach:** Employ the `PropositionExtractor` pipeline to segment long essays into sentence-level claims, score each claim against rubric criteria, and pool predicted criterion scores via evidence aggregation.
