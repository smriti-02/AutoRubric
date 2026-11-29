# AutoRubric Dataset Package — Licenses and Legal Attribution

**Package Location:** `autorubric/ml/dataset_audit/submission/`  
**Date:** November 2026  
**Auditor:** Senior ML Research Engineer & Dataset Engineer  

---

## 1. Executive Summary & Legal Policy

This package contains only datasets with **verified permissive licenses** (MIT) or **clear attribution terms** (CC BY 4.0).

No datasets governed by non-commercial restrictions (`NC` clauses), viral copyleft (`SA` clauses), or competition research rules (Kaggle Terms) are included in the primary training package.

### Operational Legal Categories:
1. **Verified Permissive:** Commercial model training and SaaS deployment explicitly permitted under standard open-source licenses (MIT).
2. **Attribution Required:** Commercial use permitted, provided conspicuous attribution and copyright notices are maintained (CC BY 4.0).
3. **Restricted (Excluded from Package):** Non-commercial academic research only; strictly prohibited from commercial model weights.

---

## 2. Licensing Audit of Package Contents

```
========================================================================================================================
DATASET ARTIFACT          UPSTREAM AUTHOR / REPOSITORY                 DECLARED LICENSE    COMMERCIAL TRAINING CLEARED?
========================================================================================================================
ricechem_train.csv        Sonkar et al. (Rice Univ / Baraniuk Lab)      MIT License         YES (Verified Permissive)
ricechem_test.csv         Sonkar et al. (Rice Univ / Baraniuk Lab)      MIT License         YES (Verified Permissive)
dsa_rubriceval.csv        Sheikh et al. (GitHub: javedkhansheikh)      MIT License         YES (Verified Permissive)
medly_english_benchmark   Medly AI (Fox et al., 2026)                  CC BY 4.0           YES (Attribution Required)
medly_maths_benchmark     Medly AI (Fox et al., 2026)                  CC BY 4.0           YES (Attribution Required)
========================================================================================================================
```

---

## 3. Detailed Legal Evidence & Terms by Dataset

---

### 3.1 RiceChem (Primary Training Dataset)

- **Artifacts:** `ricechem_train.csv`, `ricechem_test.csv`
- **License:** **MIT License**
- **Copyright Owner:** University of North Carolina at Charlotte (NLP@UNT) / Rice University (Sonkar, Ni, Tran Lu, Kincaid, Hutchinson, Baraniuk, 2024).
- **Verification Evidence:**
  - In `autorubric/ml/dataset_audit/raw_data/rice_chem/D_Rice_Chem.py`:
    ```python
    _LICENSE = "MIT"
    ...
    license=_LICENSE,
    ```
  - Original author repository: `https://github.com/luffycodes/Automated-Long-Answer-Grading` (`LICENSE`: MIT).
- **Commercial Permissibility:** **YES**. The MIT License grants unrestricted rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the software and data. Models fine-tuned on RiceChem can be deployed into commercial production without licensing encumbrance.
- **Mandatory Attribution Notice:**
  > *"This product incorporates data from RiceChem, developed by Sonkar et al. (Rice University, 2024), licensed under the MIT License."*

---

### 3.2 DSA-RubricEval (Secondary Training Dataset)

- **Artifact:** `dsa_rubriceval.csv`
- **License:** **MIT License**
- **Copyright Owner:** Javed Khan Sheikh et al. (2025/2026).
- **Verification Evidence:**
  - In `autorubric/ml/dataset_audit/raw_data/dsa_rubriceval/LICENSE`:
    ```
    MIT License
    Copyright (c) 2025 Javed Khan Sheikh
    ...
    Permission is hereby granted, free of charge, to any person obtaining a copy...
    ```
- **Commercial Permissibility:** **YES**. Permissive open-source license authorizing academic and commercial use, model fine-tuning, and modification.
- **Mandatory Attribution Notice:**
  > *"This product incorporates data from DSA-RubricEval, developed by Javed Khan Sheikh et al. (2025), licensed under the MIT License."*

---

### 3.3 Medly Marking Benchmark (Independent Evaluation Benchmark)

- **Artifacts:** `benchmarks/medly_english_benchmark.csv`, `benchmarks/medly_maths_benchmark.csv`
- **License:** **Creative Commons Attribution 4.0 International (CC BY 4.0)**
- **Copyright Owner:** Medly AI (Fox et al., 2026).
- **Verification Evidence:**
  - Upstream repository: `https://github.com/medlyai/medly-marking-benchmark` (`LICENSE`: CC BY 4.0).
- **Commercial Permissibility:** **YES**. CC BY 4.0 explicitly authorizes sharing and adaptation for any purpose, including commercial applications, provided appropriate credit is given.
- **Mandatory Attribution Notice:**
  > *"Evaluation benchmarks derived from Medly Marking Benchmark, created by Medly AI (Fox et al., 2026), available under Creative Commons Attribution 4.0 International License (CC BY 4.0)."*

---

## 4. Excluded Restricted Datasets & Legal Warnings

The following candidate datasets audited during research are **strictly excluded from this submission package** due to commercial and legal restrictions:

1. **ALICE / ALICE-LP (CC BY-NC-SA 4.0):**
   - **Restriction:** Creative Commons Non-Commercial Share-Alike.
   - **Legal Risk:** Training commercial models violates the `NC` clause; derivative models risk copyleft contamination under the `SA` clause.
2. **CSEE (CC BY-NC 4.0):**
   - **Restriction:** Strict non-commercial research license.
3. **ASAP-AES & ASAP++ (Kaggle Competition Rules):**
   - **Restriction:** The Hewlett Foundation and Kaggle terms explicitly limit data use to non-commercial academic research.
4. **ASAG2024 (Compound Academic Aggregation):**
   - **Restriction:** Ingests historical SemEval and DFG research benchmarks with non-commercial clauses.

AutoRubric enforces a strict legal boundary: **No restricted or non-commercial data is included in the production training package.**
