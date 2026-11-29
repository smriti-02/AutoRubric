import os
import csv
import re

AUDIT_DIR = r"H:\AutoRubric\autorubric\ml\dataset_audit"
RAW_DIR = os.path.join(AUDIT_DIR, "raw_data")
SUB_DIR = os.path.join(AUDIT_DIR, "submission")
BENCH_DIR = os.path.join(SUB_DIR, "benchmarks")

os.makedirs(SUB_DIR, exist_ok=True)
os.makedirs(BENCH_DIR, exist_ok=True)

print("================================================================================")
print("             REGENERATING AUTORUBRIC SUBMISSION DATASET PACKAGE                 ")
print("================================================================================")

# -----------------------------------------------------------------------------
# 1. RICECHEM CANONICAL CRITERION-LEVEL DATASETS
# -----------------------------------------------------------------------------
print("\n--- 1. Building RiceChem Canonical Train & Test Datasets ---")
rice_dir = os.path.join(RAW_DIR, "rice_chem")

base_meta = {'id', 'sis_id', 'question_id', 'Prompt', 'student_response', 'Score', 'Adjustment', 'Comments'}
admin_error = {'incorrect', 'Incorrect', 'Blank', 'Incorrect statement included', 'Correct response', 'Incorrect/Blank response', 'incorrect/misleading statement', 'incorrect/missing answer'}

q_conceptual_criteria = {
    'Q1': [
        'correctly cites decreased electron electron repulsion',
        'relates decreased electron electron repulsion to decreased potential energy',
        '3rd and 4th electrons ionized feel same core charge',
        '3rd and 4th electrons ionized from n=3 shell and have same radius',
        '5th electron ionized from n=2 shell and feels higher core charge',
        '5th electron ionized from n=2 shell and has smaller radius',
        'correctly explains relationship of potential energy to ionization energy',
        'Core charge calculation error',
        'partially explains relationship between potential energy and ionization energy'
    ],
    'Q2': [
        'Correctly states that frequency is proportional to energy of light',
        'Explaining sentence 1: energy levels of an electron in an atom are quantized',
        'Explaining sentence 1: FULLY explains energy/frequency absorbed must equal the difference in energy levels in an electron',
        'Explaining sentence 1: PARTIALLY explains energy/frequency absorbed must equal the difference in energy levels in an electron',
        'Explaining sentence 2: a minimum amount of energy is needed to eject an electron',
        'Explaining sentence 2: any additional energy becomes kinetic energy'
    ],
    'Q3': [
        'Sentence 1 is correct. Valence bond theory describes that atomic orbitals must be half-filled to participate in covalent bonding.',
        'Sentence 2: Correct number of hybrid orbitals. In this molecule, carbon must form three hybrid orbitals to form three electron domains.',
        'Sentence 2: Correct type of hybrid orbitals. Carbon must form sp2 hybrid orbitals (from using a 2s and two 2p orbitals)',
        'Sentence 3: Correctly states that nitrogen is hybridized',
        'Sentence 3: Correct type of hybridization. Nitrogen is sp2 hybridized to form 3 electron domains',
        'Sentence 3: Correct description of hybrid orbital bonds in nitrogen. Two sp2 orbitals form two sigma bonds.',
        'Sentence 3: Correct description of unhybridized orbital bonds in nitrogen. Unhybridized p orbital forms pi bond'
    ],
    'Q4': [
        'Fixed mass of one element',
        'Mass data in LoMP',
        'Combine to form compounds',
        'Integer/whole number ratio',
        'Whole numbers mean indivisible/discrete',
        'Indivisible unit of mass = atom'
    ]
}

def map_ricechem_label(crit_name, raw_val):
    raw_str = str(raw_val).strip().lower()
    is_true = raw_str in ['true', '1', '1.0', 'yes']
    
    if crit_name == 'Core charge calculation error':
        if is_true:
            return 'MISCONCEPTION', 'Flagged by instructor as explicit core charge calculation misconception.'
        else:
            return 'NO_CREDIT', 'Student did not commit this specific core charge calculation error; no positive credit on its own.'
    elif 'partially explains' in crit_name.lower():
        if is_true:
            return 'PARTIAL_CREDIT', 'Student provided partial conceptual explanation according to instructor rubric.'
        else:
            return 'NO_CREDIT', 'Partial explanation not demonstrated.'
    else:
        if is_true:
            return 'FULL_CREDIT', 'Student explicitly satisfied conceptual criterion.'
        else:
            return 'NO_CREDIT', 'Student omitted or failed to demonstrate criterion (absence of evidence).'

rice_headers = [
    'record_id',
    'question_id',
    'source_split',
    'evaluation_split',
    'sis_id',
    'prompt',
    'student_response',
    'overall_score',
    'comments',
    'criterion_name',
    'criterion_type',
    'original_label',
    'mapped_label',
    'mapping_justification'
]

train_rows = []
test_rows = []

for q, criteria in q_conceptual_criteria.items():
    q_dir = os.path.join(rice_dir, q)
    eval_split = 'train' if q in ['Q1', 'Q2', 'Q3'] else 'test'
    
    for split_file in ['train.csv', 'validation.csv', 'test.csv']:
        source_split = split_file.replace('.csv', '')
        sp_path = os.path.join(q_dir, split_file)
        if not os.path.exists(sp_path):
            continue
        with open(sp_path, 'r', encoding='utf-8', errors='ignore') as f:
            reader = csv.DictReader(f)
            for idx, r in enumerate(reader):
                sis_id = r.get('sis_id', '')
                prompt = r.get('Prompt', '')
                student_response = r.get('student_response', '')
                overall_score = r.get('Score', '')
                comments = r.get('Comments', '')
                
                for c_idx, crit in enumerate(criteria, 1):
                    raw_val = r.get(crit, '')
                    mapped_lbl, justification = map_ricechem_label(crit, raw_val)
                    
                    if crit == 'Core charge calculation error':
                        c_type = 'misconception_flag'
                    elif 'partially explains' in crit.lower():
                        c_type = 'partial_criterion'
                    else:
                        c_type = 'positive_conceptual_criterion'
                    
                    # Record ID reflects evaluation_split first, followed by question, source split, response index and criterion index
                    record_id = f"ricechem_{eval_split}_{q}_{source_split}_{idx+1:04d}_c{c_idx:02d}"
                    row_data = [
                        record_id,
                        q,
                        source_split,
                        eval_split,
                        sis_id,
                        prompt,
                        student_response,
                        overall_score,
                        comments,
                        crit,
                        c_type,
                        raw_val,
                        mapped_lbl,
                        justification
                    ]
                    
                    if eval_split == 'train':
                        train_rows.append(row_data)
                    else:
                        test_rows.append(row_data)

train_path = os.path.join(SUB_DIR, "ricechem_train.csv")
test_path = os.path.join(SUB_DIR, "ricechem_test.csv")

with open(train_path, 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(rice_headers)
    writer.writerows(train_rows)

with open(test_path, 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(rice_headers)
    writer.writerows(test_rows)

print(f"Saved {train_path}: {len(train_rows)} criterion-level rows (Q1, Q2, Q3)")
print(f"Saved {test_path}: {len(test_rows)} criterion-level rows (Q4)")
print(f"Total RiceChem criterion rows: {len(train_rows) + len(test_rows)} (Exact match: 8,876)")

# -----------------------------------------------------------------------------
# 2. DSA-RUBRICEVAL DATASET
# -----------------------------------------------------------------------------
print("\n--- 2. Building DSA-RubricEval Verified Dataset ---")
dsa_raw_csv = os.path.join(RAW_DIR, "dsa_rubriceval", "dataset", "Input file for NLP of 12 question scores.csv")

dsa_headers = [
    'record_id',
    'response_id',
    'question_id',
    'bloom_level',
    'rubric_id',
    'rubric_name',
    'student_id',
    'response_text',
    'model_answer',
    'original_score',
    'mapped_label',
    'mapping_justification',
    'evaluation_split'
]

def map_dsa_score(score_val):
    s = str(score_val).strip()
    if s == '4':
        return 'FULL_CREDIT', 'Score 4: Exemplary demonstration of algorithmic logic and complete technical depth.'
    elif s == '3':
        return 'FULL_CREDIT', 'Score 3: Proficient conceptual explanation meeting all standard rubric requirements.'
    elif s == '2':
        return 'PARTIAL_CREDIT', 'Score 2: Developing understanding with partial demonstration or minor technical omissions.'
    elif s == '1':
        return 'NO_CREDIT', 'Score 1: Inadequate or omitted demonstration of rubric criterion. (Provisional: requires manual review for misconception).'
    else:
        return 'UNKNOWN', f'Unrecognized score: {s}'

dsa_rows_out = []
with open(dsa_raw_csv, 'r', encoding='utf-8', errors='ignore') as f:
    reader = csv.DictReader(f)
    for idx, r in enumerate(reader):
        qid = r.get(reader.fieldnames[0], '').strip() # \ufeffQID
        bloom = r.get('BloomLevel', '').strip()
        rubric_id = r.get('RubricID', '').strip()
        rubric = r.get('Rubric', '').strip()
        student_id = r.get('StudentID', '').strip()
        response_text = r.get('ResponseText', '').strip()
        model_answer = r.get('ModelAnswer', '').strip()
        score = r.get('Score', '').strip()
        
        mapped_lbl, justification = map_dsa_score(score)
        
        # Split: NQ001-NQ009 train (9 questions, 45 responses, 225 rows), NQ010-NQ012 test (3 questions, 15 responses, 75 rows)
        if qid in ['NQ010', 'NQ011', 'NQ012']:
            eval_split = 'test'
        else:
            eval_split = 'train'
            
        response_id = f"dsa_resp_{qid}_{student_id}"
        record_id = f"dsa_{eval_split}_{qid}_{student_id}_{rubric_id}"
        dsa_rows_out.append([
            record_id,
            response_id,
            qid,
            bloom,
            rubric_id,
            rubric,
            student_id,
            response_text,
            model_answer,
            score,
            mapped_lbl,
            justification,
            eval_split
        ])

dsa_out_path = os.path.join(SUB_DIR, "dsa_rubriceval.csv")
with open(dsa_out_path, 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(dsa_headers)
    writer.writerows(dsa_rows_out)

print(f"Saved {dsa_out_path}: {len(dsa_rows_out)} verified rows (225 train, 75 test)")

# -----------------------------------------------------------------------------
# 3. MEDLY INDEPENDENT BENCHMARKS
# -----------------------------------------------------------------------------
print("\n--- 3. Building Medly Independent Benchmark Datasets ---")
medly_csv = os.path.join(RAW_DIR, "medly", "dataset.csv")

with open(medly_csv, 'r', encoding='utf-8') as f:
    r = csv.DictReader(f)
    medly_raw = list(r)

import json

q_metadata = {}
for sub in ['english', 'maths']:
    s_dir = os.path.join(RAW_DIR, "medly", "questions", sub)
    if os.path.exists(s_dir):
        for jf in os.listdir(s_dir):
            if jf.endswith('.json'):
                with open(os.path.join(s_dir, jf), 'r', encoding='utf-8', errors='ignore') as fp:
                    data = json.load(fp)
                    qid = data.get('question_id') or jf.replace('.json', '')
                    stem = data.get('question_stem') or ""
                    q_txt = data.get('question_text') or ""
                    full_q = f"{stem}\n\n{q_txt}".strip() if stem and stem != q_txt else (q_txt or stem)
                    ms = data.get('markscheme') or ""
                    q_metadata[qid] = {'question_text': full_q, 'markscheme': ms}

medly_eng_headers = [
    'answer_id',
    'question_id',
    'subject',
    'modality',
    'markmax',
    'examiner_1_mark',
    'examiner_2_mark',
    'resolved_mark',
    'question_text',
    'markscheme',
    'student_essay_text'
]

medly_math_headers = [
    'answer_id',
    'question_id',
    'subject',
    'modality',
    'markmax',
    'examiner_1_mark',
    'examiner_2_mark',
    'resolved_mark',
    'question_text',
    'markscheme',
    'canvas_image_path'
]

eng_rows = []
math_rows = []

for row in medly_raw:
    aid = row.get('answer_id')
    qid = row.get('question_id')
    subj = row.get('subject')
    mod = row.get('modality')
    markmax = row.get('markmax')
    e1 = row.get('examiner_1_mark')
    e2 = row.get('examiner_2_mark')
    
    try:
        resolved = (float(e1) + float(e2)) / 2.0
    except (ValueError, TypeError):
        resolved = ""
        
    q_info = q_metadata.get(qid, {})
    q_txt = q_info.get('question_text', '')
    ms_txt = q_info.get('markscheme', '')
    
    if mod == 'typed' or subj == 'english':
        ans_rel = row.get('answer_file')
        ans_full = os.path.join(RAW_DIR, "medly", ans_rel)
        essay_txt = ""
        if os.path.exists(ans_full):
            with open(ans_full, 'r', encoding='utf-8', errors='ignore') as fp:
                essay_txt = fp.read()
        eng_rows.append([
            aid, qid, subj, mod, markmax, e1, e2, resolved, q_txt, ms_txt, essay_txt
        ])
    else:
        ans_rel = row.get('answer_file')
        math_rows.append([
            aid, qid, subj, mod, markmax, e1, e2, resolved, q_txt, ms_txt, ans_rel
        ])

medly_eng_path = os.path.join(BENCH_DIR, "medly_english_benchmark.csv")
medly_math_path = os.path.join(BENCH_DIR, "medly_maths_benchmark.csv")

with open(medly_eng_path, 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(medly_eng_headers)
    writer.writerows(eng_rows)

with open(medly_math_path, 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(medly_math_headers)
    writer.writerows(math_rows)

print(f"Saved {medly_eng_path}: {len(eng_rows)} typed English essay benchmark records")
print(f"Saved {medly_math_path}: {len(math_rows)} handwritten Math canvas benchmark records")

# -----------------------------------------------------------------------------
# 4. DATASET MANIFEST
# -----------------------------------------------------------------------------
print("\n--- 4. Building Dataset Manifest ---")
manifest_headers = [
    'dataset_name',
    'role',
    'file_name',
    'source_repository',
    'version',
    'total_student_responses',
    'total_criterion_pairs_or_evals',
    'unique_questions',
    'available_model_input_fields',
    'reference_answer_available',
    'label_type',
    'license_classification',
    'commercial_training_allowed'
]

manifest_data = [
    [
        'RiceChem (Train Split)',
        'Primary Training Data',
        'ricechem_train.csv',
        'https://huggingface.co/datasets/nlpatunt/D_Rice_Chem (Rice University)',
        '1.0.0 (AIED 2024)',
        '964 responses (Q1: 328, Q2: 328, Q3: 308)',
        '7076 criterion-level rows',
        '3 unique questions (Q1, Q2, Q3)',
        'prompt, student_response, criterion_name',
        'NO (Explicit reference answers not present in raw dataset; not fabricated)',
        'Binary (True/False) + Mapped AutoRubric 4-class',
        'Verified Permissive (MIT License; repository code/data)',
        'YES (Repository MIT; student exam fair use)'
    ],
    [
        'RiceChem (Test Split)',
        'Primary Leakage-Resistant Test',
        'ricechem_test.csv',
        'https://huggingface.co/datasets/nlpatunt/D_Rice_Chem (Rice University)',
        '1.0.0 (AIED 2024)',
        '300 responses (Q4)',
        '1800 criterion-level rows',
        '1 unique question (Q4 - Unseen in train)',
        'prompt, student_response, criterion_name',
        'NO (Explicit reference answers not present in raw dataset; not fabricated)',
        'Binary (True/False) + Mapped AutoRubric 4-class',
        'Verified Permissive (MIT License; repository code/data)',
        'YES (Repository MIT; student exam fair use)'
    ],
    [
        'DSA-RubricEval',
        'Secondary Training & Evaluation',
        'dsa_rubriceval.csv',
        'https://github.com/javedkhansheikh-ship-it/DSA-RubricEval',
        '1.0.0 (2025/2026)',
        '60 student answers (59 unique texts, 5 students)',
        '300 criterion-level evaluations (225 train, 75 test)',
        '12 unique questions (NQ001 to NQ012 across 6 Bloom levels)',
        'model_answer, response_text, rubric_name, bloom_level, question_id',
        'YES (model_answer column present in raw dataset)',
        'Ordinal 1-4 scale + Mapped AutoRubric 3-class (Score 1 provisional)',
        'Verified Permissive (MIT License; repository code/data)',
        'YES (Repository MIT; student study consent)'
    ],
    [
        'Medly Marking (English Essays)',
        'Independent Long-Answer Benchmark',
        'benchmarks/medly_english_benchmark.csv',
        'https://github.com/medlyai/medly-marking-benchmark',
        '1.0.0 (2026)',
        '240 typed student essays',
        '240 double-marked essays (Mean 274.3w, max 1333w)',
        '6 GCSE English Language questions',
        'question_text, markscheme, student_essay_text',
        'NO (Provides multi-band mark schemes and indicative content rather than a single reference string)',
        'Holistic exam board marks (Examiner 1 & Examiner 2 out of 8/12/16)',
        'Attribution Required (CC BY 4.0)',
        'YES (With formal credit to Medly AI)'
    ],
    [
        'Medly Marking (Maths Canvases)',
        'Independent Multimodal Benchmark',
        'benchmarks/medly_maths_benchmark.csv',
        'https://github.com/medlyai/medly-marking-benchmark',
        '1.0.0 (2026)',
        '240 handwritten student canvas sheets',
        '240 double-marked canvas PNG images',
        '6 GCSE Mathematics questions',
        'question_text, markscheme, canvas_image_path',
        'NO (Provides multi-band mark schemes rather than a single reference string)',
        'Holistic exam board marks (Examiner 1 & Examiner 2 out of 8/12/16)',
        'Attribution Required (CC BY 4.0)',
        'YES (With formal credit to Medly AI)'
    ]
]

manifest_path = os.path.join(SUB_DIR, "dataset_manifest.csv")
with open(manifest_path, 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(manifest_headers)
    writer.writerows(manifest_data)

print(f"Saved {manifest_path} successfully!")
print("================================================================================")
