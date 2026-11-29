# AutoRubric Dataset Package — Licenses and Legal Attribution

**Package Location:** `autorubric/ml/dataset_audit/submission/`  
**Date:** November 2026  
**Auditor:** Senior ML Research Engineer & Dataset Engineer  

---

## 1. Executive Summary & Legal Policy

This package contains only datasets with **verified permissive upstream open-source licenses** (MIT) or **clear attribution terms** (CC BY 4.0).

No datasets governed by non-commercial restrictions (`NC` clauses), viral copyleft (`SA` clauses), or competition research rules (Kaggle Terms) are included in the primary training package.

### Operational Legal Categories:
1. **Verified Permissive Upstream (MIT):** Repository code, schema, and author annotations are licensed under the standard permissive MIT License.
2. **Attribution Required (CC BY 4.0):** Repository contents permitted for adaptation and evaluation, provided conspicuous attribution and copyright notices are maintained.
3. **Restricted (Excluded from Package):** Non-commercial academic research only; strictly prohibited from commercial model weights.

---

## 2. Licensing Audit of Package Contents

```
========================================================================================================================
DATASET ARTIFACT          UPSTREAM AUTHOR / REPOSITORY                 DECLARED LICENSE    COMMERCIAL STATUS & CAVEATS
========================================================================================================================
ricechem_train.csv        Sonkar et al. (Rice Univ / Baraniuk Lab)      MIT License         PERMISSIVE REPO; Subject to student IP notice
ricechem_test.csv         Sonkar et al. (Rice Univ / Baraniuk Lab)      MIT License         PERMISSIVE REPO; Subject to student IP notice
dsa_rubriceval.csv        Sheikh et al. (GitHub: javedkhansheikh)      MIT License         PERMISSIVE REPO; Subject to student IP notice
medly_english_benchmark   Medly AI (Fox et al., 2026)                  CC BY 4.0           ATTRIBUTION REQUIRED; Independent eval only
medly_maths_benchmark     Medly AI (Fox et al., 2026)                  CC BY 4.0           ATTRIBUTION REQUIRED; Independent eval only
========================================================================================================================
```

---

## 3. Critical Legal Caveat: Student-Submitted Content & Unverified Rights

> [!WARNING]
> **Important Legal Boundary: Do Not Assume Blanket Clearance from Repository Licenses**  
> While the upstream software code, data schemas, and researcher-created rubric annotations are licensed under permissive open-source licenses (MIT or CC BY 4.0), the verbatim student answers embedded within these datasets originated from student test-takers in university and secondary school courses.
>
> A repository owner placing an MIT `LICENSE` file on a GitHub repository does **not** automatically extinguish student copyright or constitute an express commercial assignment of third-party student intellectual property.

### Rights Not Independently Verified:
1. **Individual Student Copyright Assignment:** Upstream publications (Sonkar et al., 2024; Sheikh et al., 2025) do not provide explicit documentation of individual copyright transfer or commercial sub-licensing waivers signed by student test-takers.
2. **Institutional Data Use Scope:** While student responses were fully anonymized (stripping PII to comply with FERPA in the US and GDPR in the UK/EU) under academic Institutional Review Board (IRB) approvals, those approvals typically cover educational research purposes.
3. **Fair Use vs. Commercial SaaS Deployment:** Fine-tuning an ML model on publicly released academic text corpora generally falls under computational research fair use (e.g. *Authors Guild v. Google*), but deploying model weights into a for-profit commercial SaaS product may carry latent copyright risks if challenged.

### Practical Engineering Recommendation:
- Use RiceChem and DSA-RubricEval for initial prototype development, benchmark baselines, architecture validation, and research publications.
- Prior to commercial production deployment, AutoRubric should conduct a formal IP clearance review and transition primary production training to proprietary, explicitly licensed student submissions collected with full commercial release terms.

---

## 4. Detailed Legal Evidence & Terms by Dataset

---

### 4.1 RiceChem (Primary Training Dataset)

- **Artifacts:** `ricechem_train.csv`, `ricechem_test.csv`
- **Upstream License:** **MIT License**
- **Copyright Owner:** University of North Carolina at Charlotte (NLP@UNT) / Rice University (Sonkar, Ni, Tran Lu, Kincaid, Hutchinson, Baraniuk, 2024).
- **Verification Evidence:**
  - In `autorubric/ml/dataset_audit/raw_data/rice_chem/D_Rice_Chem.py`:
    ```python
    _LICENSE = "MIT"
    ...
    license=_LICENSE,
    ```
  - Original author repository: `https://github.com/luffycodes/Automated-Long-Answer-Grading` (`LICENSE`: MIT).
- **Upstream Permissibility:** The MIT License grants unrestricted rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the software and data.
- **Unverified Rights:** Student exam authorship rights were not individually documented upstream; production deployment requires standard institutional IP review.
- **Mandatory Attribution Notice:**
  > *"This product incorporates data from RiceChem, developed by Sonkar et al. (Rice University, 2024), licensed under the MIT License."*

---

### 4.2 DSA-RubricEval (Secondary Training Dataset)

- **Artifact:** `dsa_rubriceval.csv`
- **Upstream License:** **MIT License**
- **Copyright Owner:** Javed Khan Sheikh et al. (2025/2026).
- **Verification Evidence:**
  - In `autorubric/ml/dataset_audit/raw_data/dsa_rubriceval/LICENSE`:
    ```
    MIT License
    Copyright (c) 2025 Javed Khan Sheikh
    ...
    Permission is hereby granted, free of charge, to any person obtaining a copy...
    ```
- **Upstream Permissibility:** Permissive open-source license authorizing use, model fine-tuning, and modification.
- **Unverified Rights:** Study cohort student consent details (5 students) were not independently published; commercial deployment should verify student release terms.
- **Mandatory Attribution Notice:**
  > *"This product incorporates data from DSA-RubricEval, developed by Javed Khan Sheikh et al. (2025), licensed under the MIT License."*

---

### 4.3 Medly Marking Benchmark (Independent Evaluation Benchmark)

- **Artifacts:** `benchmarks/medly_english_benchmark.csv`, `benchmarks/medly_maths_benchmark.csv`
- **Upstream License:** **Creative Commons Attribution 4.0 International (CC BY 4.0)**
- **Copyright Owner:** Medly AI (Fox et al., 2026).
- **Verification Evidence:**
  - Upstream repository: `https://github.com/medlyai/medly-marking-benchmark` (`LICENSE`: CC BY 4.0).
- **Upstream Permissibility:** CC BY 4.0 explicitly authorizes sharing and adaptation for any purpose, including commercial applications, provided appropriate credit is given.
- **Mandatory Attribution Notice:**
  > *"Evaluation benchmarks derived from Medly Marking Benchmark, created by Medly AI (Fox et al., 2026), available under Creative Commons Attribution 4.0 International License (CC BY 4.0)."*

---

## 5. Excluded Restricted Datasets & Legal Warnings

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
