import os
import json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUDIT_DIR = os.path.join(BASE_DIR, "audit_results")
summary_file = os.path.join(AUDIT_DIR, "all_audits_summary.json")

with open(summary_file, "r", encoding="utf-8") as f:
    audits = json.load(f)

metadata = {
    "rice_chem": {
        "dataset_key": "rice_chem",
        "official_name": "RiceChem (Automated Long Answer Grading)",
        "source_url": "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem",
        "original_repo": "https://github.com/luffycodes/Automated-Long-Answer-Grading",
        "paper_citation": "Sonkar et al. (AIED 2024), 'Automated Long Answer Grading with RiceChem Dataset'",
        "license": "Verified Permissive (MIT License)",
        "commercial_use_allowed": True,
        "language": "English",
        "dataset_type": "TYPE A (Student answers with fine-grained criterion-level human grades)",
        "training_suitability": "Primary training candidate",
        "total_student_answers": 1264,
        "total_questions": 4,
        "total_conceptual_criteria": 27,
        "total_raw_rubric_columns": 36,
        "total_criterion_evaluation_pairs": 8876,
        "suitability_reason": "Contains authentic long answers (mean 124.8 words, max 386 words) with 27 conceptual criteria across 4 questions, evaluated with binary presence/absence flags and explicit misconception flags by college instructors (8,876 usable training pairs).",
        "local_path": "autorubric/ml/dataset_audit/raw_data/rice_chem"
    },
    "jorgpt": {
        "dataset_key": "jorgpt",
        "official_name": "JorGPT (Multilingual CS Student Answers & Grading Dataset)",
        "source_url": "https://zenodo.org/records/18981627",
        "original_repo": "https://github.com/UFV-INGINF/JorGPT",
        "paper_citation": "Sanchez-Soriano et al. (2026), 'A Multilingual Dataset of Student Answers, Human Grading, and Multi-LLM Evaluations for Automated Assessment Research using JorGPT'",
        "license": "Attribution Required (CC BY 4.0)",
        "commercial_use_allowed": True,
        "language": "English & Spanish",
        "dataset_type": "TYPE B (Student answers with overall human grades + qualitative feedback)",
        "training_suitability": "Supplementary / Validation candidate",
        "total_student_answers": "183 local slice (3,041 in full Zenodo archive)",
        "total_questions": 10,
        "suitability_reason": "Contains authentic college-level computer science responses (mean 84.4 words, max 226 words). Downloaded local slice has 183 student responses across 10 questions with teacher grades (0-10) and qualitative feedback. Best suited for holistic validation and feedback gap analysis.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/jorgpt"
    },
    "dsa_rubriceval": {
        "dataset_key": "dsa_rubriceval",
        "official_name": "DSA-RubricEval",
        "source_url": "https://github.com/javedkhansheikh-ship-it/DSA-RubricEval",
        "original_repo": "https://github.com/javedkhansheikh-ship-it/DSA-RubricEval",
        "paper_citation": "Sheikh et al. (2025/2026), 'DSA-RubricEval: Pedagogically Grounded Rubric Assessment for Data Structures & Algorithms'",
        "license": "Verified Permissive (MIT License)",
        "commercial_use_allowed": True,
        "language": "English",
        "dataset_type": "TYPE A (Student answers with criterion-level human grades)",
        "training_suitability": "Primary training candidate",
        "total_student_answers": "60 responses (59 unique response texts across 5 students)",
        "total_questions": 12,
        "total_rubric_dimensions": 5,
        "total_rubric_criteria": 60,
        "total_criterion_evaluation_pairs": 300,
        "suitability_reason": "Evaluates technical long answers in DSA across 5 distinct rubric dimensions (Explanation, Comparison, Terminology, Logical Flow, Use Case) aligned with Bloom's taxonomy, evaluated on a 1-4 ordinal scale (300 evaluation records in NLP CSV).",
        "local_path": "autorubric/ml/dataset_audit/raw_data/dsa_rubriceval"
    },
    "medly": {
        "dataset_key": "medly",
        "official_name": "Medly Marking Benchmark",
        "source_url": "https://github.com/medlyai/medly-marking-benchmark",
        "original_repo": "https://github.com/medlyai/medly-marking-benchmark",
        "paper_citation": "Fox et al. (2026), 'LLM Performance on a Real, Double-Marked GCSE Benchmark'",
        "license": "Attribution Required (CC BY 4.0)",
        "commercial_use_allowed": True,
        "language": "English",
        "dataset_type": "TYPE B (Multimodal student answers with double human examiner marks & mark schemes)",
        "training_suitability": "Primary independent evaluation candidate",
        "total_student_answers": "480 total (240 typed English essays, 240 handwritten math canvases)",
        "total_questions": 12,
        "suitability_reason": "Provides 240 full-page GCSE English essays (mean 274.3 words, max 1,333 words) double-marked by 2 senior examiners with full mark schemes; plus 240 handwritten math canvas sheets. Primary independent evaluation benchmark for long-answer scoring.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/medly"
    },
    "alice": {
        "dataset_key": "alice",
        "official_name": "ALICE (A Large-Scale German Benchmark for Rubric-Based ASAS)",
        "source_url": "https://github.com/Szhifan/emnlp2026alice",
        "original_repo": "https://aclanthology.org/2026.emnlp-main.667/",
        "paper_citation": "Sun et al. (EMNLP 2026), 'Alice: A Large-Scale German Benchmark for Rubric-Based Multi-Dimensional Automatic Short Answer Scoring'",
        "license": "Restricted (CC BY-NC-SA 4.0)",
        "commercial_use_allowed": False,
        "language": "German",
        "dataset_type": "TYPE A (Student answers with fine-grained Knowledge Element & Skill rubric scores)",
        "training_suitability": "Research benchmark only (German)",
        "total_student_answers": "16,572 total (10,781 in train.json, 2,695 in test_ua.json, 3,096 in test_uq.json)",
        "total_questions": 112,
        "suitability_reason": "16,572 student answers across 112 questions from school Physics, Chemistry, Biology, and Math, with explicit Knowledge Element rubrics (0-3). Restricted to non-commercial research by CC BY-NC-SA 4.0 and in German.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/alice"
    },
    "asap_plus_plus": {
        "dataset_key": "asap_plus_plus",
        "official_name": "ASAP++ (Attribute-Enriched Essay Scoring)",
        "source_url": "https://huggingface.co/datasets/nlpatunt/D_ASAP_plus_plus",
        "original_repo": "https://sandeepmathias.github.io/asap_plus_plus/",
        "paper_citation": "Mathias & Bhattacharyya (LREC 2018), 'ASAP++: Enriching the ASAP Automated Essay Grading Dataset with Essay Attribute Scores'",
        "license": "Restricted (Kaggle Research Derived)",
        "commercial_use_allowed": False,
        "language": "English",
        "dataset_type": "TYPE D (Long essays with trait-level writing quality scores)",
        "training_suitability": "Not suitable for answer checker (Writing traits)",
        "total_student_answers": 7480,
        "suitability_reason": "Contains 7,480 essays scored across 6 writing traits (Content, Organization, Word Choice, Fluency, Conventions, Prompt Adherence). Measures writing quality rather than conceptual correctness.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/asap_plus_plus"
    },
    "asap_aes": {
        "dataset_key": "asap_aes",
        "official_name": "ASAP-AES (Hewlett Foundation Automated Essay Scoring)",
        "source_url": "https://www.kaggle.com/c/asap-aes",
        "original_repo": "https://huggingface.co/datasets/nlpatunt/D_ASAP-AES",
        "paper_citation": "Shermis & Hamner (2012), 'Contrasting State-of-the-Art Automated Scoring of Essays: Analysis'",
        "license": "Restricted (Kaggle Competition Rules)",
        "commercial_use_allowed": False,
        "language": "English",
        "dataset_type": "TYPE D (Long essays with holistic writing-quality scores)",
        "training_suitability": "Not suitable for answer checker (Writing quality)",
        "total_student_answers": "12,976 total (9,083 in train.csv, 2,595 in validation.csv, 1,300 in test.csv)",
        "suitability_reason": "Contains 12,976 essays across 8 prompts. Focuses strictly on holistic writing proficiency without reference answer verification or criterion-level conceptual grading.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/asap_aes"
    },
    "csee": {
        "dataset_key": "csee",
        "official_name": "CSEE (Chinese Student English Essays)",
        "source_url": "https://huggingface.co/datasets/nlpatunt/D_CSEE",
        "original_repo": "https://huggingface.co/datasets/Xiaochr/Chinese-Student-English-Essay",
        "paper_citation": "Xiao et al. (LAK 2025), 'Human-AI Collaborative Essay Scoring: A Dual-Process Framework with LLMs'",
        "license": "Restricted (CC BY-NC 4.0)",
        "commercial_use_allowed": False,
        "language": "English (Chinese EFL High School)",
        "dataset_type": "TYPE D (Student essays with broad linguistic dimension scores)",
        "training_suitability": "Not suitable for answer checker (Writing quality)",
        "total_student_answers": "500 sample analyzed (2,500 total corpus)",
        "suitability_reason": "Contains high school English writing essays scored on Content, Language, and Structure. Lacks factual reference answers and subject-matter conceptual criteria.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/csee"
    },
    "asag2024": {
        "dataset_key": "asag2024",
        "official_name": "ASAG2024 (Automated Short Answer Grading Benchmark)",
        "source_url": "https://huggingface.co/datasets/Meyerger/ASAG2024",
        "original_repo": "https://github.com/GeroVanMi/ASAG2024",
        "paper_citation": "Meyer et al. (SIGCSE-Virtual 2024), 'ASAG2024: A Combined Benchmark for Short Answer Grading'",
        "license": "Restricted (Compound Academic Aggregation)",
        "commercial_use_allowed": False,
        "language": "English",
        "dataset_type": "TYPE B & C (Short answers with holistic normalized grades)",
        "training_suitability": "Supplementary transfer candidate",
        "total_student_answers": "17,089 total (15,190 in train.parquet, 1,899 in test.parquet)",
        "suitability_reason": "Aggregates 7 historical benchmarks (SciEntsBank, Beetle, SAF, Mohler, Stita, CU-NLP, DigiKlausur). 72.2% of answers are under 20 words (mean 24.7 words). Excellent for semantic alignment, but cannot train long-answer models alone.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/asag2024"
    },
    "mohler": {
        "dataset_key": "mohler",
        "official_name": "Mohler ASAG (Texas Computer Science)",
        "source_url": "https://huggingface.co/datasets/nkazi/MohlerASAG",
        "original_repo": "https://aclanthology.org/P11-1076/",
        "paper_citation": "Mohler et al. (ACL 2011), 'Learning to Grade Short Answer Questions using Semantic Similarity Measures and Dependency Graph Alignments'",
        "license": "Attribution Required (CC BY 4.0)",
        "commercial_use_allowed": True,
        "language": "English",
        "dataset_type": "TYPE B (Short student answers with holistic 0-5 scores from 2 raters)",
        "training_suitability": "Supplementary transfer candidate",
        "total_student_answers": "2,273 open-ended responses across 79 questions",
        "suitability_reason": "Contains 2,273 CS responses across 79 questions, but average length is only 21.1 words (56.1% under 20 words). Ingested already inside ASAG2024.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/mohler"
    }
}

inventory = {}
for k, meta in metadata.items():
    audit_data = audits.get(k, {})
    inventory[k] = {
        "metadata": meta,
        "audit_statistics": audit_data
    }

inv_path = os.path.join(BASE_DIR, "dataset_inventory.json")
with open(inv_path, "w", encoding="utf-8") as f:
    json.dump(inventory, f, indent=2)

print("Saved reconciled dataset_inventory.json successfully!")
