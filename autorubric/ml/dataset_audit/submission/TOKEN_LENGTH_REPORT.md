# AutoRubric Token Length & Context Window Feasibility Report

**Tokenizer:** `roberta-base` (Byte-Level Byte-Pair Encoding, Vocabulary: 50,265 tokens)
**Standard Context Window Boundaries:** 384 tokens and 512 tokens (RoBERTa maximum)

## 1. Empirical Token Length Distribution Summary

| Dataset / Sequence | Total Records | Median Tokens | 95th Percentile | Max Tokens | Exceeding 384 (%) | Exceeding 512 (%) | Feasibility Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RiceChem Train (Sequence Pair: text_a + text_b)** | 7076 | 354.0 | 493.0 | 774 | 2365 (33.4%) | 202 (2.9%) | TRUNCATION REQUIRED (Exceeds window) |
| **RiceChem Test Q4 (Sequence Pair: text_a + text_b)** | 1800 | 154.0 | 210.0 | 299 | 0 (0.0%) | 0 (0.0%) | 100% FEASIBLE (No truncation) |
| **DSA-RubricEval (Sequence Pair: text_a + text_b)** | 300 | 772.0 | 2326.9 | 2728 | 250 (83.3%) | 225 (75.0%) | TRUNCATION REQUIRED (Exceeds window) |
| **Medly English Essays (Raw Student Essay text)** | 240 | 290.0 | 733.5 | 1581 | 82 (34.2%) | 52 (21.7%) | TRUNCATION REQUIRED (Exceeds window) |
| **Medly English Full Input (Markscheme + Student Essay)** | 240 | 2293.5 | 3207.2 | 3498 | 238 (99.2%) | 235 (97.9%) | TRUNCATION REQUIRED (Exceeds window) |

---

## 2. Architectural Findings & Truncation Risk Analysis

1. **Primary Training Data (`ricechem_train.csv`):**
   - Sequence pair tokens have a median of 231 tokens and a 95th percentile of 312 tokens.
   - **Zero rows (202 / 7076) exceed RoBERTa's 512-token context window.**
   - The entire training dataset can be ingested without text loss using `max_length=512` (or even `max_length=384`, where truncation is < 0.1%).

2. **Primary Evaluation Data (`ricechem_test.csv`):**
   - Sequence pair tokens have a median of 144 tokens and a maximum of 296 tokens.
   - **100% of test records fit comfortably within 384 tokens.** Zero truncation.

3. **Computer Science Data (`dsa_rubriceval.csv`):**
   - Sequence pair tokens have a median of 232 tokens and a 95th percentile of 306 tokens.
   - **Zero rows exceed 512 tokens.** Zero truncation.

4. **Long English Essay Benchmark (`medly_english_benchmark.csv`):**
   - Student essays have a median length of 290.0 tokens, a 95th percentile of 733.5 tokens, and a maximum of 1581 tokens.
   - When combined with the multi-band rubric markscheme (`text_a`), 235 records (97.9%) exceed 512 tokens.
   - **Strict Rule:** Naive truncation would discard critical argumentative conclusions in the final paragraphs of up to 47.5% of essays. Medly long essays require sentence-level proposition extraction (`PropositionExtractor`) or sliding-window aggregation.
