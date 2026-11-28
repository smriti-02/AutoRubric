import os
import glob
import json
import csv
import re
import numpy as np

AUDIT_DIR = r"H:\AutoRubric\autorubric\ml\dataset_audit"
RAW_DIR = os.path.join(AUDIT_DIR, "raw_data")

print("================================================================================")
print("                    AUTORUBRIC RECONCILIATION AUDIT SCRIPT")
print("================================================================================")

# -----------------------------------------------------------------------------
# 1. RICECHEM: 27 vs 35 criteria & MIT vs CC BY 4.0
# -----------------------------------------------------------------------------
print("\n--- 1. RICECHEM ---")
rice_dir = os.path.join(RAW_DIR, "rice_chem")
base_meta_cols = {'id', 'sis_id', 'question_id', 'prompt', 'Prompt', 'student_response', 'score', 'Score', 'comments', 'Comments', 'Adjustment', 'Unnamed: 0'}
admin_error_cols = {'incorrect', 'Incorrect', 'Blank', 'Incorrect statement included', 'Correct response', 'Incorrect/Blank response', 'incorrect/misleading statement', 'incorrect/missing answer'}

q_stats = {}
all_csv_cols = set()
all_conceptual_criteria = set()
total_rice_records = 0

for q in ['Q1', 'Q2', 'Q3', 'Q4']:
    train_f = os.path.join(rice_dir, q, 'train.csv')
    val_f = os.path.join(rice_dir, q, 'validation.csv')
    test_f = os.path.join(rice_dir, q, 'test.csv')
    
    q_rows = 0
    for sf in [train_f, val_f, test_f]:
        with open(sf, 'r', encoding='utf-8') as fp:
            r = csv.reader(fp)
            h = next(r)
            q_rows += sum(1 for _ in r)
    total_rice_records += q_rows
    
    with open(train_f, 'r', encoding='utf-8') as fp:
        r = csv.reader(fp)
        header = next(r)
        
    crit_cols = [c for c in header if c not in base_meta_cols and not c.startswith('Unnamed')]
    conceptual = [c for c in crit_cols if c not in admin_error_cols]
    
    all_csv_cols.update(crit_cols)
    all_conceptual_criteria.update(conceptual)
    q_stats[q] = {
        'rows': q_rows,
        'all_criteria_cols': len(crit_cols),
        'conceptual_count': len(conceptual),
        'conceptual_list': conceptual,
        'admin_cols': [c for c in crit_cols if c in admin_error_cols]
    }
    print(f"{q}: {q_rows} responses | {len(crit_cols)} total criteria cols | {len(conceptual)} conceptual criteria | Admin/Meta: {q_stats[q]['admin_cols']}")

print(f"Total Student Responses across Q1-Q4: {total_rice_records}")
print(f"Total Unique Conceptual Criteria across Q1-Q4: {len(all_conceptual_criteria)}")
print(f"Total Unique Raw Rubric Columns across Q1-Q4: {len(all_csv_cols)}")

# Inspect D_Rice_Chem.py
py_file = os.path.join(rice_dir, "D_Rice_Chem.py")
if os.path.exists(py_file):
    with open(py_file, 'r', encoding='utf-8') as fp:
        code = fp.read()
        for line in code.splitlines():
            if 'license' in line.lower():
                print(f"  D_Rice_Chem.py license line: {line.strip()}")

# -----------------------------------------------------------------------------
# 2. JORGPT: 183 vs 3,041 records
# -----------------------------------------------------------------------------
print("\n--- 2. JORGPT ---")
jorgpt_csv = os.path.join(RAW_DIR, "jorgpt", "dataset_en.csv")
if os.path.exists(jorgpt_csv):
    with open(jorgpt_csv, 'r', encoding='utf-8', errors='ignore') as fp:
        reader = csv.DictReader(fp)
        rows = list(reader)
        print(f"Downloaded dataset_en.csv slice rows: {len(rows)}")
        # Check available keys in row
        if rows:
            print(f"Keys: {list(rows[0].keys())}")
            q_ids = set(r.get('Question_ID') or r.get('question_id') or r.get('Question') for r in rows)
            print(f"Unique questions in slice: {len(q_ids)}")

# Check jorgpt_repo README
jrepo_readme = os.path.join(RAW_DIR, "jorgpt_repo", "README.md")
if os.path.exists(jrepo_readme):
    with open(jrepo_readme, 'r', encoding='utf-8') as fp:
        print("jorgpt_repo README excerpt:")
        print(fp.read()[:600])

# -----------------------------------------------------------------------------
# 3. MEDLY: answer lengths & modalities
# -----------------------------------------------------------------------------
print("\n--- 3. MEDLY ---")
medly_csv = os.path.join(RAW_DIR, "medly", "dataset.csv")
with open(medly_csv, 'r', encoding='utf-8') as fp:
    r = csv.DictReader(fp)
    medly_rows = list(r)

print(f"Total rows in dataset.csv: {len(medly_rows)}")
by_modality = {}
for row in medly_rows:
    mod = row.get('modality')
    by_modality[mod] = by_modality.get(mod, 0) + 1
print(f"Modality breakdown: {by_modality}")

typed_lengths = []
for row in medly_rows:
    if row.get('modality') == 'typed':
        ans_file = os.path.join(RAW_DIR, "medly", row.get('answer_file'))
        if os.path.exists(ans_file):
            with open(ans_file, 'r', encoding='utf-8', errors='ignore') as fp:
                txt = fp.read()
                words = len(re.findall(r'\b\w+\b', txt))
                typed_lengths.append(words)

print(f"Typed English Essays with text files found: {len(typed_lengths)}")
arr = np.array(typed_lengths)
print(f"  Mean: {np.mean(arr):.2f}")
print(f"  Median: {np.median(arr):.2f}")
print(f"  Min: {np.min(arr)}")
print(f"  Max: {np.max(arr)}")
print(f"  P25: {np.percentile(arr, 25):.2f}, P75: {np.percentile(arr, 75):.2f}")
print(f"  < 20 words: {np.sum(arr < 20)} ({np.sum(arr < 20)/len(arr)*100:.2f}%)")
print(f"  20-100 words: {np.sum((arr >= 20) & (arr <= 100))} ({np.sum((arr >= 20) & (arr <= 100))/len(arr)*100:.2f}%)")
print(f"  100-250 words: {np.sum((arr > 100) & (arr <= 250))} ({np.sum((arr > 100) & (arr <= 250))/len(arr)*100:.2f}%)")
print(f"  > 250 words: {np.sum(arr > 250)} ({np.sum(arr > 250)/len(arr)*100:.2f}%)")

# -----------------------------------------------------------------------------
# 4. ASAP-AES: 9,083 vs 12,976 records
# -----------------------------------------------------------------------------
print("\n--- 4. ASAP-AES ---")
asap_dir = os.path.join(RAW_DIR, "asap_aes")
total_asap = 0
for sf in ['train.csv', 'validation.csv', 'test.csv']:
    p = os.path.join(asap_dir, sf)
    if os.path.exists(p):
        with open(p, 'r', encoding='utf-8', errors='ignore') as fp:
            cnt = sum(1 for _ in fp) - 1
            total_asap += cnt
            print(f"  {sf}: {cnt} records")
print(f"Total across splits: {total_asap}")

# -----------------------------------------------------------------------------
# 5. ALICE: 10,781 vs 15,481 records (or 16,572)
# -----------------------------------------------------------------------------
print("\n--- 5. ALICE ---")
alice_p = os.path.join(RAW_DIR, "alice", "unzipped", "alice_data_public")
total_alice = 0
for sf in ['train.json', 'test_ua.json', 'test_uq.json']:
    p = os.path.join(alice_p, sf)
    if os.path.exists(p):
        with open(p, 'r', encoding='utf-8') as fp:
            d = json.load(fp)
            total_alice += len(d)
            print(f"  {sf}: {len(d)} records")
print(f"Total across train + test_ua + test_uq: {total_alice}")

# Check README in alice repo
alice_readme = os.path.join(RAW_DIR, "alice", "README.md")
if os.path.exists(alice_readme):
    with open(alice_readme, 'r', encoding='utf-8') as fp:
        print("ALICE README excerpt:")
        for line in fp:
            if 'record' in line.lower() or 'sample' in line.lower() or '15' in line or '10' in line:
                print("  ", line.strip())

# -----------------------------------------------------------------------------
# 6. DSA-RUBRICEVAL: 300 student answers vs 9,521 evaluations
# -----------------------------------------------------------------------------
print("\n--- 6. DSA-RUBRICEVAL ---")
dsa_csv = os.path.join(RAW_DIR, "dsa_rubriceval", "dataset", "Input file for NLP of 12 question scores.csv")
if os.path.exists(dsa_csv):
    with open(dsa_csv, 'r', encoding='utf-8', errors='ignore') as fp:
        r = csv.DictReader(fp)
        dsa_rows = list(r)
        print(f"Total evaluation rows in CSV: {len(dsa_rows)}")
        print(f"Headers: {list(dsa_rows[0].keys())}")
        
        # Check student answers column
        ans_col = [k for k in dsa_rows[0].keys() if 'response' in k.lower() or 'answer' in k.lower()][0]
        stu_col = [k for k in dsa_rows[0].keys() if 'student' in k.lower()][0]
        crit_col = [k for k in dsa_rows[0].keys() if 'rubric' in k.lower() or 'criterion' in k.lower()][0]
        bloom_col = [k for k in dsa_rows[0].keys() if 'bloom' in k.lower()][0]
        
        responses = set(row.get(ans_col) for row in dsa_rows if row.get(ans_col))
        students = set(row.get(stu_col) for row in dsa_rows if row.get(stu_col))
        criteria = set(row.get(crit_col) for row in dsa_rows if row.get(crit_col))
        bloom_levels = set(row.get(bloom_col) for row in dsa_rows if row.get(bloom_col))
        
        print(f"Unique response texts: {len(responses)}")
        print(f"Unique students: {len(students)} -> {sorted(list(students))}")
        print(f"Unique rubric criteria: {len(criteria)}")
        print(f"Bloom levels: {bloom_levels}")
        
        # Count evaluations per response
        from collections import Counter
        resp_counts = Counter(row.get(ans_col) for row in dsa_rows)
        print(f"Average evaluations per unique response text: {len(dsa_rows)/len(responses):.1f}")
