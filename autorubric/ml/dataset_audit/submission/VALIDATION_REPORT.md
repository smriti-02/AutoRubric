# AutoRubric Submission Package — Comprehensive Validation Report

**Overall Suite Status:** 100% ALL CHECKS PASSED
**Total Automated Checks:** 35

## 1. Summary of Automated Verification Checks

| Verification Check | Status | Details / Evidence |
| :--- | :--- | :--- |
| **Row Count: ricechem_train.csv** | PASS | Expected 7076, parsed 7076 |
| **Columns: ricechem_train.csv** | PASS | All 16 present |
| **ID Uniqueness: ricechem_train.csv** | PASS | Unique: 7076/7076 |
| **Row Count: ricechem_test.csv** | PASS | Expected 1800, parsed 1800 |
| **Columns: ricechem_test.csv** | PASS | All 16 present |
| **ID Uniqueness: ricechem_test.csv** | PASS | Unique: 1800/1800 |
| **Row Count: dsa_rubriceval.csv** | PASS | Expected 300, parsed 300 |
| **Columns: dsa_rubriceval.csv** | PASS | All 19 present |
| **ID Uniqueness: dsa_rubriceval.csv** | PASS | Unique: 300/300 |
| **Row Count: medly_english_benchmark.csv** | PASS | Expected 240, parsed 240 |
| **Columns: medly_english_benchmark.csv** | PASS | All 14 present |
| **ID Uniqueness: medly_english_benchmark.csv** | PASS | Unique: 240/240 |
| **Row Count: medly_maths_benchmark.csv** | PASS | Expected 240, parsed 240 |
| **Columns: medly_maths_benchmark.csv** | PASS | All 13 present |
| **ID Uniqueness: medly_maths_benchmark.csv** | PASS | Unique: 240/240 |
| **Row Count: dataset_manifest.csv** | PASS | Expected 5, parsed 5 |
| **Columns: dataset_manifest.csv** | PASS | All 14 present |
| **ID Uniqueness: dataset_manifest.csv** | PASS | Unique: 5/5 |
| **RiceChem Allowed Labels** | PASS | Found labels: {'MISCONCEPTION', 'PARTIAL_CREDIT', 'UNLABELED', 'NO_CREDIT', 'FULL_CREDIT'} |
| **RiceChem Unlabeled Isolation** | PASS | Found 0 unlabeled rows flagged usable for training. |
| **RiceChem Empty Response Isolation** | PASS | Found 0 empty responses flagged usable for training. |
| **RiceChem Question-to-Split Assignment** | PASS | Train questions: {'Q2', 'Q1', 'Q3'}, Test questions: {'Q4'} |
| **RiceChem Evaluation Split Field** | PASS | Train eval_splits: {'train'}, Test eval_splits: {'test'} |
| **RiceChem Zero Response Leakage** | PASS | Leaked response IDs: set() |
| **DSA-RubricEval Allowed Labels** | PASS | Found DSA labels: {'PARTIAL_CREDIT', 'FULL_CREDIT', 'NO_CREDIT'} |
| **DSA Exactly 5 Criteria Per Response** | PASS | Responses with != 5 criteria: 0 |
| **DSA Response Grouping & Zero Leakage** | PASS | Leaked DSA responses across splits: 0 |
| **DSA Question-to-Split Assignment** | PASS | Train Qs match: True, Test Qs match: True |
| **DSA Zero Question Overlap** | PASS | Overlapping questions: set() |
| **RiceChem Usable Train Count** | PASS | Expected 5,520, got 5520 |
| **RiceChem Usable Test Count** | PASS | Expected 1,434, got 1434 |
| **DSA Usable Train Count** | PASS | Expected 225, got 225 |
| **DSA Usable Test Count** | PASS | Expected 75, got 75 |
| **Combined Usable Train Count** | PASS | Expected 5,745 (5520 + 225), got 5745 |
| **Combined Usable Test Count** | PASS | Expected 1,509 (1434 + 75), got 1509 |

---

## 2. Usable Supervised Training & Testing Breakdown

| Dataset / Partition | Total Canonical Rows | Unlabeled Withheld Rows | Empty Response Rows | **Usable Supervised Pairs** | Unique Responses |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **RiceChem Train (Q1–Q3)** | 7,076 | 1,424 | 132 | **5,520** | 750 |
| **RiceChem Test (Q4)** | 1,800 | 360 | 6 | **1,434** | 239 |
| **DSA-RubricEval Train** | 225 | 0 | 0 | **225** | 45 |
| **DSA-RubricEval Test** | 75 | 0 | 0 | **75** | 15 |
| **Combined Supervised Train** | 7,301 | 1,424 | 132 | **5,745** | 795 |
| **Combined Supervised Test** | 1,875 | 360 | 6 | **1,509** | 254 |
| **Total Usable Pairs** | 9,176 | 1,784 | 138 | **7,254** | 1,049 |
| *Medly English Benchmark* | 240 | 0 | 0 | *(Independent Eval)* | 240 essays |
| *Medly Maths Benchmark* | 240 | 0 | 0 | *(Independent Eval)* | 240 canvases |
