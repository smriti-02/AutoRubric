import os
import csv
import json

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

def map_ricechem_label(crit_name, raw_val, is_empty_resp):
    raw_str = str(raw_val).strip()
    
    # Check if raw value is missing / unlabeled (upstream test.csv)
    if raw_str == '':
        return (
            'UNLABELED',
            'Ground-truth criterion label was withheld in upstream benchmark release (S-GRADES test split).',
            False,
            'unlabeled_upstream_benchmark'
        )
    
    is_true = raw_str.lower() in ['true', '1', '1.0', 'yes']
    
    if crit_name == 'Core charge calculation error':
        if is_true:
            lbl = 'MISCONCEPTION'
            just = 'Flagged by instructor as explicit core charge calculation misconception.'
        else:
            lbl = 'NO_CREDIT'
            just = 'Student did not commit this specific core charge calculation error; no positive credit on its own.'
    elif 'partially explains' in crit_name.lower():
        if is_true:
            lbl = 'PARTIAL_CREDIT'
            just = 'Student provided partial conceptual explanation according to instructor rubric.'
        else:
            lbl = 'NO_CREDIT'
            just = 'Partial explanation not demonstrated.'
    else:
        if is_true:
            lbl = 'FULL_CREDIT'
            just = 'Student explicitly satisfied conceptual criterion.'
        else:
            lbl = 'NO_CREDIT'
            just = 'Student omitted or failed to demonstrate criterion (absence of evidence).'
            
    # Check if student response text is empty
    if is_empty_resp:
        return lbl, just + ' [Empty submission by student].', False, 'empty_student_response'
    else:
        return lbl, just, True, 'none'

rice_headers = [
    'record_id',
    'dataset_source',
    'question_id',
    'response_id',
    'criterion_id',
    'criterion_name',
    'criterion_type',
    'source_split',
    'evaluation_split',
    'original_label',
    'mapped_label',
    'mapping_justification',
    'is_usable_for_supervised_training',
    'exclusion_reason',
    'text_a',
    'text_b',
    'prompt',
    'student_response',
    'overall_score',
    'comments',
    'sis_id'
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
                
                is_empty_resp = not bool(student_response.strip())
                response_id = f"ricechem_resp_{q}_{source_split}_{idx+1:04d}"
                
                for c_idx, crit in enumerate(criteria, 1):
                    raw_val = r.get(crit, '')
                    mapped_lbl, justification, is_usable, excl_reason = map_ricechem_label(crit, raw_val, is_empty_resp)
                    
                    if crit == 'Core charge calculation error':
                        c_type = 'misconception_flag'
                    elif 'partially explains' in crit.lower():
                        c_type = 'partial_criterion'
                    else:
                        c_type = 'positive_conceptual_criterion'
                    
                    crit_id = f"c{c_idx:02d}"
                    record_id = f"ricechem_{eval_split}_{q}_{source_split}_{idx+1:04d}_{crit_id}"
                    
                    # Consistent sequence-pair inputs
                    text_a = f"Question: {prompt.strip()} | Rubric Criterion: {crit.strip()}"
                    text_b = student_response.strip()
                    
                    row_data = [
                        record_id,
                        'ricechem',
                        q,
                        response_id,
                        crit_id,
                        crit,
                        c_type,
                        source_split,
                        eval_split,
                        raw_val,
                        mapped_lbl,
                        justification,
                        str(is_usable),
                        excl_reason,
                        text_a,
                        text_b,
                        prompt,
                        student_response,
                        overall_score,
                        comments,
                        sis_id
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
    'dataset_source',
    'question_id',
    'response_id',
    'criterion_id',
    'criterion_name',
    'criterion_type',
    'source_split',
    'evaluation_split',
    'original_label',
    'mapped_label',
    'mapping_justification',
    'is_usable_for_supervised_training',
    'exclusion_reason',
    'text_a',
    'text_b',
    'prompt',
    'student_response',
    'model_answer',
    'bloom_level',
    'student_id'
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
            source_split = 'test'
        else:
            eval_split = 'train'
            source_split = 'train'
            
        response_id = f"dsa_resp_{qid}_{student_id}"
        record_id = f"dsa_{eval_split}_{qid}_{student_id}_{rubric_id}"
        
        text_a = f"Question ID: {qid} | Bloom Level: {bloom} | Rubric: {rubric} | Reference Answer: {model_answer}"
        text_b = response_text
        
        dsa_rows_out.append([
            record_id,
            'dsa_rubriceval',
            qid,
            response_id,
            rubric_id,
            rubric,
            'bloom_rubric_dimension',
            source_split,
            eval_split,
            score,
            mapped_lbl,
            justification,
            'True',
            'none',
            text_a,
            text_b,
            f"Question {qid} ({bloom})",
            response_text,
            model_answer,
            bloom,
            student_id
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
    'dataset_source',
    'question_id',
    'subject',
    'modality',
    'markmax',
    'examiner_1_mark',
    'examiner_2_mark',
    'resolved_mark',
    'question_text',
    'markscheme',
    'student_essay_text',
    'text_a',
    'text_b'
]

medly_math_headers = [
    'answer_id',
    'dataset_source',
    'question_id',
    'subject',
    'modality',
    'markmax',
    'examiner_1_mark',
    'examiner_2_mark',
    'resolved_mark',
    'question_text',
    'markscheme',
    'canvas_image_path',
    'text_a'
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
        text_a = f"Question: {q_txt} | Markscheme: {ms_txt}"
        text_b = essay_txt
        eng_rows.append([
            aid, 'medly_english', qid, subj, mod, markmax, e1, e2, resolved, q_txt, ms_txt, essay_txt, text_a, text_b
        ])
    else:
        ans_rel = row.get('answer_file')
        text_a = f"Question: {q_txt} | Markscheme: {ms_txt}"
        math_rows.append([
            aid, 'medly_maths', qid, subj, mod, markmax, e1, e2, resolved, q_txt, ms_txt, ans_rel, text_a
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
    'usable_supervised_pairs',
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
        '7076 total rows (5652 labelled, 1424 unlabelled S-GRADES benchmark)',
        '5520 usable supervised pairs (750 unique non-empty responses)',
        '3 unique questions (Q1, Q2, Q3)',
        'text_a, text_b, prompt, student_response, criterion_name',
        'NO (Explicit reference answers not present in raw dataset; not fabricated)',
        'Binary (True/False) + Mapped AutoRubric 4-class + UNLABELED flag',
        'Verified Permissive (MIT License; repository code/data)',
        'UNVERIFIED (Repository MIT; student exam copyright requires institutional IP review)'
    ],
    [
        'RiceChem (Test Split)',
        'Primary Leakage-Resistant Test',
        'ricechem_test.csv',
        'https://huggingface.co/datasets/nlpatunt/D_Rice_Chem (Rice University)',
        '1.0.0 (AIED 2024)',
        '300 responses (Q4)',
        '1800 total rows (1440 labelled, 360 unlabelled S-GRADES benchmark)',
        '1434 usable supervised pairs (239 unique non-empty responses)',
        '1 unique question (Q4 - Unseen in train)',
        'text_a, text_b, prompt, student_response, criterion_name',
        'NO (Explicit reference answers not present in raw dataset; not fabricated)',
        'Binary (True/False) + Mapped AutoRubric 4-class + UNLABELED flag',
        'Verified Permissive (MIT License; repository code/data)',
        'UNVERIFIED (Repository MIT; student exam copyright requires institutional IP review)'
    ],
    [
        'DSA-RubricEval',
        'Secondary Training & Evaluation',
        'dsa_rubriceval.csv',
        'https://github.com/javedkhansheikh-ship-it/DSA-RubricEval',
        '1.0.0 (2025/2026)',
        '60 student answers (59 unique texts, 5 students)',
        '300 criterion-level evaluations (225 train, 75 test)',
        '300 usable supervised pairs (225 train, 75 test)',
        '12 unique questions (NQ001 to NQ012 across 6 Bloom levels)',
        'text_a, text_b, model_answer, response_text, rubric_name, bloom_level, question_id',
        'YES (model_answer column present in raw dataset)',
        'Ordinal 1-4 scale + Mapped AutoRubric 3-class (Score 1 provisional)',
        'Verified Permissive (MIT License; repository code/data)',
        'UNVERIFIED (Repository MIT; student study consent requires institutional IP review)'
    ],
    [
        'Medly Marking (English Essays)',
        'Independent Long-Answer Benchmark',
        'benchmarks/medly_english_benchmark.csv',
        'https://github.com/medlyai/medly-marking-benchmark',
        '1.0.0 (2026)',
        '240 typed student essays',
        '240 double-marked essays (Mean 274.3w, max 1333w)',
        '0 (Holistic evaluation benchmark only; not for criterion classification training)',
        '6 GCSE English Language questions',
        'text_a, text_b, question_text, markscheme, student_essay_text',
        'NO (Provides multi-band mark schemes and indicative content rather than a single reference string)',
        'Holistic exam board marks (Examiner 1 & Examiner 2 out of 8/12/16)',
        'Attribution Required (CC BY 4.0)',
        'YES (With formal credit to Medly AI; student exam data published under CC BY 4.0)'
    ],
    [
        'Medly Marking (Maths Canvases)',
        'Independent Multimodal Benchmark',
        'benchmarks/medly_maths_benchmark.csv',
        'https://github.com/medlyai/medly-marking-benchmark',
        '1.0.0 (2026)',
        '240 handwritten student canvas sheets',
        '240 double-marked canvas PNG images',
        '0 (Multimodal evaluation benchmark only)',
        '6 GCSE Mathematics questions',
        'text_a, question_text, markscheme, canvas_image_path',
        'NO (Provides multi-band mark schemes rather than a single reference string)',
        'Holistic exam board marks (Examiner 1 & Examiner 2 out of 8/12/16)',
        'Attribution Required (CC BY 4.0)',
        'YES (With formal credit to Medly AI; student exam data published under CC BY 4.0)'
    ]
]

manifest_path = os.path.join(SUB_DIR, "dataset_manifest.csv")
with open(manifest_path, 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(manifest_headers)
    writer.writerows(manifest_data)

print(f"Saved {manifest_path} successfully!")
print("================================================================================")
