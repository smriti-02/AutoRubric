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
        "license": "MIT / CC BY 4.0",
        "commercial_use_allowed": True,
        "language": "English",
        "dataset_type": "TYPE A (Student answers with criterion-level human grades)",
        "training_suitability": "Primary training candidate",
        "suitability_reason": "Contains true long answers (mean 125 words, multi-paragraph chemistry reasoning) with 27 discrete rubric criteria evaluated with binary True/False labels by college instructors.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/rice_chem"
    },
    "jorgpt": {
        "dataset_key": "jorgpt",
        "official_name": "JorGPT (Multilingual CS Student Answers & Grading Dataset)",
        "source_url": "https://zenodo.org/records/18981627",
        "original_repo": "https://github.com/UFV-INGINF/JorGPT",
        "paper_citation": "Sanchez-Soriano et al. (2026), 'A Multilingual Dataset of Student Answers, Human Grading, and Multi-LLM Evaluations for Automated Assessment Research using JorGPT'",
        "license": "CC BY 4.0",
        "commercial_use_allowed": True,
        "language": "English & Spanish",
        "dataset_type": "TYPE B (Student answers with overall human grades + qualitative feedback)",
        "training_suitability": "Primary training candidate",
        "suitability_reason": "Contains authentic college-level computer science responses (mean 84 words, technical explanations of TDD, MockMvc, REST, OOP) with human professor grades and paragraph-length corrective feedback.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/jorgpt"
    },
    "dsa_rubriceval": {
        "dataset_key": "dsa_rubriceval",
        "official_name": "DSA-RubricEval",
        "source_url": "https://github.com/javedkhansheikh-ship-it/DSA-RubricEval",
        "original_repo": "https://github.com/javedkhansheikh-ship-it/DSA-RubricEval",
        "paper_citation": "Sheikh et al. (2025/2026), 'DSA-RubricEval: Pedagogically Grounded Rubric Assessment for Data Structures & Algorithms'",
        "license": "MIT",
        "commercial_use_allowed": True,
        "language": "English",
        "dataset_type": "TYPE A (Student answers with criterion-level human grades)",
        "training_suitability": "Primary training candidate",
        "suitability_reason": "Evaluates technical long answers in DSA across 5 distinct rubric dimensions (Explanation, Comparison, Terminology, Logical Flow, Use Case) with multi-rater human scores on a 1-4 scale.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/dsa_rubriceval"
    },
    "medly": {
        "dataset_key": "medly",
        "official_name": "Medly Marking Benchmark",
        "source_url": "https://github.com/medlyai/medly-marking-benchmark",
        "original_repo": "https://github.com/medlyai/medly-marking-benchmark",
        "paper_citation": "Fox et al. (2026), 'LLM Performance on a Real, Double-Marked GCSE Benchmark'",
        "license": "CC BY 4.0",
        "commercial_use_allowed": True,
        "language": "English",
        "dataset_type": "TYPE B (Student essays with double human examiner marks & mark schemes)",
        "training_suitability": "Independent evaluation candidate",
        "suitability_reason": "Provides full-page GCSE English essays (mean 274 words, 43% >250 words) double-marked by professional examiners with complete official mark schemes; ideal as a test set for long-answer evaluation.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/medly"
    },
    "alice": {
        "dataset_key": "alice",
        "official_name": "ALICE (A Large-Scale German Benchmark for Rubric-Based ASAS)",
        "source_url": "https://github.com/Szhifan/emnlp2026alice",
        "original_repo": "https://aclanthology.org/2026.emnlp-main.667/",
        "paper_citation": "Sun et al. (EMNLP 2026), 'Alice: A Large-Scale German Benchmark for Rubric-Based Multi-Dimensional Automatic Short Answer Scoring'",
        "license": "CC BY-NC-SA 4.0",
        "commercial_use_allowed": False,
        "language": "German",
        "dataset_type": "TYPE A (Student answers with fine-grained Knowledge Element & Skill rubric scores)",
        "training_suitability": "Supplementary training candidate",
        "suitability_reason": "Over 15,000 records across school Physics, Chemistry, Biology, and Math, with explicit Knowledge Element rubrics. Limited by German language and CC BY-NC-SA non-commercial license.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/alice"
    },
    "asap_plus_plus": {
        "dataset_key": "asap_plus_plus",
        "official_name": "ASAP++ (Attribute-Enriched Essay Scoring)",
        "source_url": "https://huggingface.co/datasets/nlpatunt/D_ASAP_plus_plus",
        "original_repo": "https://sandeepmathias.github.io/asap_plus_plus/",
        "paper_citation": "Mathias & Bhattacharyya (LREC 2018), 'ASAP++: Enriching the ASAP Automated Essay Grading Dataset with Essay Attribute Scores'",
        "license": "Academic Research / Kaggle terms",
        "commercial_use_allowed": False,
        "language": "English",
        "dataset_type": "TYPE D (Long essays with trait-level writing quality scores)",
        "training_suitability": "Supplementary training candidate",
        "suitability_reason": "Has 7,480 multi-paragraph essays with 6 trait rubrics (Content, Organization, Word Choice, Sentence Fluency, Conventions, Prompt Adherence), but focuses on writing quality rather than conceptual correctness.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/asap_plus_plus"
    },
    "asap_aes": {
        "dataset_key": "asap_aes",
        "official_name": "ASAP-AES (Hewlett Foundation Automated Essay Scoring)",
        "source_url": "https://www.kaggle.com/c/asap-aes",
        "original_repo": "https://huggingface.co/datasets/nlpatunt/D_ASAP-AES",
        "paper_citation": "Shermis & Hamner (2012), 'Contrasting State-of-the-Art Automated Scoring of Essays: Analysis'",
        "license": "Kaggle Competition Terms (Non-commercial)",
        "commercial_use_allowed": False,
        "language": "English",
        "dataset_type": "TYPE D (Long essays with holistic writing-quality scores)",
        "training_suitability": "Not suitable for current project",
        "suitability_reason": "Focuses strictly on holistic writing proficiency without reference answer verification or criterion-level conceptual grading.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/asap_aes"
    },
    "csee": {
        "dataset_key": "csee",
        "official_name": "CSEE (Chinese Student English Essays)",
        "source_url": "https://huggingface.co/datasets/nlpatunt/D_CSEE",
        "original_repo": "https://huggingface.co/datasets/Xiaochr/Chinese-Student-English-Essay",
        "paper_citation": "Xiao et al. (LAK 2025), 'Human-AI Collaborative Essay Scoring: A Dual-Process Framework with LLMs'",
        "license": "Research / S-GRADES",
        "commercial_use_allowed": False,
        "language": "English (Chinese EFL High School)",
        "dataset_type": "TYPE D (Student essays with broad linguistic dimension scores)",
        "training_suitability": "Supplementary training candidate",
        "suitability_reason": "Contains 2,500 high school essays scored on Content, Language, and Structure, but lacks factual question-reference pairs.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/csee"
    },
    "asag2024": {
        "dataset_key": "asag2024",
        "official_name": "ASAG2024 (Automated Short Answer Grading Benchmark)",
        "source_url": "https://huggingface.co/datasets/Meyerger/ASAG2024",
        "original_repo": "https://github.com/GeroVanMi/ASAG2024",
        "paper_citation": "Meyer et al. (SIGCSE-Virtual 2024), 'ASAG2024: A Combined Benchmark for Short Answer Grading'",
        "license": "Mixed (Inherits component licenses: CC BY, Academic)",
        "commercial_use_allowed": False,
        "language": "English",
        "dataset_type": "TYPE B & C (Short answers with holistic grades and source datasets)",
        "training_suitability": "Supplementary training candidate",
        "suitability_reason": "Aggregates 7 datasets (SciEntsBank, Beetle, SAF, Mohler, Stita, CU-NLP, DigiKlausur). 72% of answers are under 20 words (mean 24.7 words). Excellent for semantic alignment, but cannot train long-answer models alone.",
        "local_path": "autorubric/ml/dataset_audit/raw_data/asag2024"
    },
    "mohler": {
        "dataset_key": "mohler",
        "official_name": "Mohler ASAG (Texas Computer Science)",
        "source_url": "https://huggingface.co/datasets/nkazi/MohlerASAG",
        "original_repo": "https://aclanthology.org/P11-1076/",
        "paper_citation": "Mohler et al. (ACL 2011), 'Learning to Grade Short Answer Questions using Semantic Similarity Measures and Dependency Graph Alignments'",
        "license": "CC BY 4.0",
        "commercial_use_allowed": True,
        "language": "English",
        "dataset_type": "TYPE B (Short student answers with holistic 0-5 scores from 2 raters)",
        "training_suitability": "Supplementary training candidate",
        "suitability_reason": "Contains 2,442 CS responses, but average length is only 21 words (56% under 20 words). Already included in ASAG2024.",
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

print("Saved dataset_inventory.json successfully!")
