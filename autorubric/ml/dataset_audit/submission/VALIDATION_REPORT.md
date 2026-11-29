# AutoRubric Submission Package — Data Integrity & CSV Validation Report

**Validation Timestamp:** November 2026
**Overall Status:** ALL TESTS PASSED (100% VERIFIED)

---

## 1. Summary of Validated Artifacts

| File Name | Expected Rows | Parsed Rows | Columns | Row Count | Schema | ID Uniqueness | Split Integrity |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ricechem_train.csv` | 7076 | 7076 | 14 | PASS | PASS | PASS | PASS |
| `ricechem_test.csv` | 1800 | 1800 | 14 | PASS | PASS | PASS | PASS |
| `dsa_rubriceval.csv` | 300 | 300 | 13 | PASS | PASS | PASS | PASS |
| `medly_english_benchmark.csv` | 240 | 240 | 11 | PASS | PASS | PASS | PASS |
| `medly_maths_benchmark.csv` | 240 | 240 | 11 | PASS | PASS | PASS | PASS |
| `dataset_manifest.csv` | 5 | 5 | 13 | PASS | PASS | PASS | PASS |

---

## 2. Key Integrity Checks

1. **Multiline Quoted String Parsing:**  
   Every CSV was verified with an RFC 4180 compliant parser. Verbatim student essays containing linebreaks, quotation marks, and commas parse without delimiter misalignment.

2. **RiceChem Split Provenance Verification:**  
   - `ricechem_train.csv` contains strictly Q1, Q2, Q3 (7,076 rows, `evaluation_split='train'`).
   - `ricechem_test.csv` contains strictly Q4 (1,800 rows, `evaluation_split='test'`).
   - Original author splits (`train`, `validation`, `test`) are preserved in `source_split`.
   - All record IDs use evaluation split prefixes (`ricechem_train_...` and `ricechem_test_...`).

3. **DSA-RubricEval Response Grouping & Leakage Elimination:**  
   - Exactly 60 stable response entities (`response_id = dsa_resp_{QID}_{StudentID}`).
   - Exactly 5 rubric evaluations per response entity.
   - **Zero response leakage**: 45 responses (225 rows) strictly in `train`, 15 responses (75 rows) strictly in `test`.
   - **Question-disjoint**: Questions NQ001–NQ009 in train; NQ010–NQ012 in test.

4. **Training Arithmetic Reconciliation:**  
   - RiceChem Train: 7,076  
   - RiceChem Test: 1,800  
   - DSA Train: 225  
   - DSA Test: 75  
   - **Combined Train:** **7,301 criterion-level pairs**  
   - **Combined Test:** **1,875 criterion-level pairs**  
   - **Total Combined:** **9,176 canonical training pairs**  
