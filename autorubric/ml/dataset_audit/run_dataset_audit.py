import os
import csv
import json
import re
import numpy as np
from collections import Counter, defaultdict
import pyarrow.parquet as pq

BASE_DIR = os.path.dirname(__file__)
RAW_DIR = os.path.join(BASE_DIR, "raw_data")
RESULTS_DIR = os.path.join(BASE_DIR, "audit_results")
os.makedirs(RESULTS_DIR, exist_ok=True)

def calc_length_stats(lengths):
    if not lengths:
        return {}
    arr = np.array(lengths)
    n = len(arr)
    return {
        "count": int(n),
        "mean": round(float(np.mean(arr)), 2),
        "median": round(float(np.median(arr)), 2),
        "min": int(np.min(arr)),
        "max": int(np.max(arr)),
        "p25": round(float(np.percentile(arr, 25)), 2),
        "p75": round(float(np.percentile(arr, 75)), 2),
        "pct_below_20": round(float(np.sum(arr < 20) / n * 100), 2),
        "pct_20_to_100": round(float(np.sum((arr >= 20) & (arr <= 100)) / n * 100), 2),
        "pct_100_to_250": round(float(np.sum((arr > 100) & (arr <= 250)) / n * 100), 2),
        "pct_above_250": round(float(np.sum(arr > 250) / n * 100), 2),
    }

def count_words(text):
    if not text:
        return 0
    return len(re.findall(r"\b\w+\b", str(text)))

# -------------------------------------------------------------
# 1. RiceChem Audit
# -------------------------------------------------------------
def audit_rice_chem():
    print("Auditing RiceChem...")
    rice_dir = os.path.join(RAW_DIR, "rice_chem")
    all_rows = []
    questions = set()
    criteria_names = set()
    lengths = []
    scores = []
    missing_answers = 0
    missing_prompts = 0
    sample_records = []
    
    for q in ["Q1", "Q2", "Q3", "Q4"]:
        q_dir = os.path.join(rice_dir, q)
        if not os.path.isdir(q_dir):
            continue
        for split in ["train.csv", "validation.csv", "test.csv"]:
            p = os.path.join(q_dir, split)
            if not os.path.exists(p) or os.path.getsize(p) < 200:
                continue
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                reader = csv.DictReader(f)
                crit_cols = [c for c in reader.fieldnames if c not in ["sis_id", "Prompt", "student_response", "Score", "incorrect", "Adjustment", "Comments", "question_id"]]
                criteria_names.update(crit_cols)
                for row in reader:
                    resp = (row.get("student_response") or "").strip()
                    prompt = (row.get("Prompt") or "").strip()
                    score = row.get("Score", "")
                    all_rows.append(row)
                    questions.add(prompt[:100])
                    if not resp:
                        missing_answers += 1
                    else:
                        lengths.append(count_words(resp))
                    if not prompt:
                        missing_prompts += 1
                    if score:
                        try:
                            scores.append(float(score))
                        except (ValueError, TypeError):
                            pass
                    if len(sample_records) < 3 and resp:
                        crit_dict = {c: row.get(c) for c in crit_cols}
                        sample_records.append({
                            "question_id": q,
                            "prompt": prompt[:200] + "...",
                            "student_response": resp[:300] + "...",
                            "score": score,
                            "criteria_evaluations": crit_dict,
                            "comments": row.get("Comments", "")
                        })

    stats = calc_length_stats(lengths)
    out = {
        "dataset_name": "RiceChem",
        "domain": "Chemistry (College-level General Chemistry)",
        "educational_level": "Undergraduate",
        "total_records": len(all_rows),
        "total_questions": len(questions),
        "total_rubric_criteria": len(criteria_names),
        "criteria_list": sorted(list(criteria_names)),
        "length_stats": stats,
        "score_distribution": {
            "mean_score": round(float(np.mean(scores)), 2) if scores else None,
            "min_score": float(np.min(scores)) if scores else None,
            "max_score": float(np.max(scores)) if scores else None,
        },
        "missing_answers": missing_answers,
        "missing_prompts": missing_prompts,
        "sample_records": sample_records
    }
    with open(os.path.join(RESULTS_DIR, "rice_chem_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return out

# -------------------------------------------------------------
# 2. JorGPT Audit
# -------------------------------------------------------------
def audit_jorgpt():
    print("Auditing JorGPT...")
    p = os.path.join(RAW_DIR, "jorgpt", "dataset_en.csv")
    if not os.path.exists(p) or os.path.getsize(p) < 200:
        return {"error": "JorGPT file not found or empty"}
    
    all_rows = []
    questions = set()
    lengths = []
    teacher_grades = []
    missing_answers = 0
    missing_questions = 0
    sample_records = []
    
    with open(p, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.DictReader(f)
        for row in reader:
            all_rows.append(row)
            q_text = (row.get("question_text") or "").strip()
            ans = (row.get("student_answer") or "").strip()
            grade = row.get("teacher_grade", "")
            
            if q_text:
                questions.add(q_text)
            else:
                missing_questions += 1
                
            if ans:
                lengths.append(count_words(ans))
            else:
                missing_answers += 1
                
            if grade:
                try:
                    teacher_grades.append(float(grade))
                except (ValueError, TypeError):
                    pass
                    
            if len(sample_records) < 3 and ans:
                sample_records.append({
                    "question_id": row.get("question_id"),
                    "question_text": q_text[:200] + "...",
                    "ideal_answer": (row.get("ideal_answer") or "")[:250] + "...",
                    "student_answer": ans[:300] + "...",
                    "teacher_grade": grade,
                    "teacher_feedback": row.get("teacher_feedback", ""),
                    "deepseek_grade": row.get("deepseek_grade")
                })
                
    stats = calc_length_stats(lengths)
    out = {
        "dataset_name": "JorGPT",
        "domain": "Computer Science (Software Eng, TDD, Spring Boot, Java/C)",
        "educational_level": "Undergraduate",
        "total_records": len(all_rows),
        "total_questions": len(questions),
        "length_stats": stats,
        "teacher_grade_distribution": {
            "mean": round(float(np.mean(teacher_grades)), 2) if teacher_grades else None,
            "median": round(float(np.median(teacher_grades)), 2) if teacher_grades else None,
            "min": float(np.min(teacher_grades)) if teacher_grades else None,
            "max": float(np.max(teacher_grades)) if teacher_grades else None,
        },
        "missing_answers": missing_answers,
        "missing_questions": missing_questions,
        "sample_records": sample_records
    }
    with open(os.path.join(RESULTS_DIR, "jorgpt_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return out

# -------------------------------------------------------------
# 3. DSA-RubricEval Audit
# -------------------------------------------------------------
def audit_dsa_rubriceval():
    print("Auditing DSA-RubricEval...")
    p = os.path.join(RAW_DIR, "dsa_rubriceval", "dataset", "Input file for NLP of 12 question scores.csv")
    if not os.path.exists(p):
        return {"error": "DSA-RubricEval file not found"}
        
    all_rows = []
    questions = set()
    rubric_ids = set()
    rubric_names = set()
    students = set()
    lengths = []
    scores = []
    bloom_levels = Counter()
    missing_answers = 0
    sample_records = []
    
    with open(p, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.DictReader(f)
        for row in reader:
            all_rows.append(row)
            qid = (row.get("QID") or "").strip()
            rubric_id = (row.get("RubricID") or "").strip()
            rubric = (row.get("Rubric") or "").strip()
            student_id = (row.get("StudentID") or "").strip()
            resp = (row.get("ResponseText") or "").strip()
            model_ans = (row.get("ModelAnswer") or "").strip()
            score = (row.get("Score") or "").strip()
            bloom = (row.get("BloomLevel") or "").strip()
            
            if qid:
                questions.add(qid)
            if rubric_id:
                rubric_ids.add(rubric_id)
            if rubric:
                rubric_names.add(rubric)
            if student_id:
                students.add(student_id)
            if bloom:
                bloom_levels[bloom] += 1
                
            if resp:
                lengths.append(count_words(resp))
            else:
                missing_answers += 1
                
            if score:
                try:
                    scores.append(float(score))
                except (ValueError, TypeError):
                    pass
                    
            if len(sample_records) < 3 and resp:
                sample_records.append({
                    "question_id": qid,
                    "bloom_level": bloom,
                    "rubric_criterion": f"{rubric} ({rubric_id})",
                    "student_id": "MASKED_STUDENT",
                    "response_text": resp[:300] + "...",
                    "model_answer": model_ans[:250] + "...",
                    "criterion_score": score
                })
                
    stats = calc_length_stats(lengths)
    score_dist = Counter(scores)
    total_scores = len(scores)
    score_pcts = {k: round(v / total_scores * 100, 2) for k, v in sorted(score_dist.items())}
    
    out = {
        "dataset_name": "DSA-RubricEval",
        "domain": "Computer Science (Data Structures & Algorithms)",
        "educational_level": "Undergraduate",
        "total_records": len(all_rows),
        "total_questions": len(questions),
        "total_students": len(students),
        "total_rubric_criteria": len(rubric_ids),
        "rubric_dimensions": sorted(list(rubric_names)),
        "bloom_distribution": dict(bloom_levels),
        "score_distribution": score_pcts,
        "length_stats": stats,
        "missing_answers": missing_answers,
        "sample_records": sample_records
    }
    with open(os.path.join(RESULTS_DIR, "dsa_rubriceval_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return out

# -------------------------------------------------------------
# 4. Medly Marking Benchmark Audit
# -------------------------------------------------------------
def audit_medly():
    print("Auditing Medly Marking Benchmark...")
    medly_dir = os.path.join(RAW_DIR, "medly")
    csv_path = os.path.join(medly_dir, "dataset.csv")
    if not os.path.exists(csv_path):
        return {"error": "Medly dataset.csv not found"}
        
    all_rows = []
    lengths = []
    ex1_marks = []
    ex2_marks = []
    mark_diffs = []
    sample_records = []
    
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            all_rows.append(row)
            m1 = row.get("examiner_1_mark")
            m2 = row.get("examiner_2_mark")
            ans_rel = row.get("answer_file")
            subj = row.get("subject")
            
            ans_text = ""
            if ans_rel and ans_rel.endswith(".txt"):
                ans_path = os.path.join(medly_dir, ans_rel)
                if os.path.exists(ans_path):
                    with open(ans_path, "r", encoding="utf-8", errors="ignore") as af:
                        ans_text = af.read()
                        lengths.append(count_words(ans_text))
                        
            if m1 and m2:
                try:
                    f1 = float(m1)
                    f2 = float(m2)
                    ex1_marks.append(f1)
                    ex2_marks.append(f2)
                    mark_diffs.append(abs(f1 - f2))
                except (ValueError, TypeError):
                    pass
                    
            if len(sample_records) < 3 and ans_text:
                q_id = row.get("question_id")
                q_json_path = os.path.join(medly_dir, "questions", subj, f"{q_id}.json")
                q_data = {}
                if os.path.exists(q_json_path):
                    with open(q_json_path, "r", encoding="utf-8") as qf:
                        q_data = json.load(qf)
                sample_records.append({
                    "answer_id": row.get("answer_id"),
                    "question_id": q_id,
                    "subject": subj,
                    "modality": row.get("modality"),
                    "markmax": row.get("markmax"),
                    "examiner_1_mark": m1,
                    "examiner_2_mark": m2,
                    "question_text": (q_data.get("question_text") or "")[:200] + "...",
                    "markscheme_sample": (q_data.get("markscheme") or "")[:250] + "...",
                    "student_answer_sample": ans_text[:300] + "..."
                })

    stats = calc_length_stats(lengths)
    out = {
        "dataset_name": "Medly Marking Benchmark",
        "domain": "English Language & Mathematics",
        "educational_level": "GCSE (Secondary / High School Grade 10)",
        "total_records": len(all_rows),
        "typed_english_essays": len(lengths),
        "handwritten_maths_canvases": len(all_rows) - len(lengths),
        "english_essay_length_stats": stats,
        "inter_examiner_agreement": {
            "mean_examiner_1": round(float(np.mean(ex1_marks)), 2) if ex1_marks else None,
            "mean_examiner_2": round(float(np.mean(ex2_marks)), 2) if ex2_marks else None,
            "mean_absolute_difference": round(float(np.mean(mark_diffs)), 2) if mark_diffs else None,
            "exact_agreement_pct": round(float(np.sum(np.array(mark_diffs) == 0) / len(mark_diffs) * 100), 2) if mark_diffs else None,
            "within_1_mark_pct": round(float(np.sum(np.array(mark_diffs) <= 1) / len(mark_diffs) * 100), 2) if mark_diffs else None,
        },
        "sample_records": sample_records
    }
    with open(os.path.join(RESULTS_DIR, "medly_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return out

# -------------------------------------------------------------
# 5. ALICE Audit
# -------------------------------------------------------------
def audit_alice():
    print("Auditing ALICE...")
    alice_data_dir = os.path.join(RAW_DIR, "alice", "unzipped", "alice_data_public")
    train_path = os.path.join(alice_data_dir, "train.json")
    if not os.path.exists(train_path):
        return {"error": "ALICE train.json not found"}
        
    with open(train_path, "r", encoding="utf-8") as f:
        train_data = json.load(f)
        
    lengths = []
    lp_scores = Counter()
    ke_scores = Counter()
    sk_scores = Counter()
    questions = set()
    sample_records = []
    
    # Load question meta
    q_meta = {}
    meta_dir = os.path.join(alice_data_dir, "question_meta")
    for mf in os.listdir(meta_dir):
        if mf.endswith(".json"):
            subj = mf.replace(".json", "")
            with open(os.path.join(meta_dir, mf), "r", encoding="utf-8") as f:
                q_meta[subj] = json.load(f)
                
    for item in train_data:
        ans = (item.get("answer") or "").strip()
        lengths.append(count_words(ans))
        qid = item.get("question_id")
        questions.add(qid)
        lp = item.get("learning_performance")
        if lp is not None:
            lp_scores[str(lp)] += 1
            
        ke = item.get("knowledge_elements", {})
        for k, v in ke.items():
            ke_scores[str(v)] += 1
            
        sk = item.get("skills", {})
        for s, v in sk.items():
            sk_scores[str(v)] += 1
            
        if len(sample_records) < 3 and len(ans) > 30:
            subj = qid.split("_")[0] if qid else ""
            meta_item = q_meta.get(subj, {}).get(qid, {})
            sample_records.append({
                "id": item.get("id"),
                "question_id": qid,
                "subject": subj,
                "prompt": (meta_item.get("prompt") or "")[:200] + "...",
                "solution": (meta_item.get("solution") or "")[:200] + "...",
                "student_answer": ans[:250] + "...",
                "learning_performance_score": lp,
                "knowledge_element_scores": ke,
                "skills_scores": sk
            })

    stats = calc_length_stats(lengths)
    out = {
        "dataset_name": "ALICE",
        "domain": "Physics, Chemistry, Biology, Mathematics (German)",
        "educational_level": "Secondary / High School",
        "total_train_records": len(train_data),
        "total_unique_questions": len(questions),
        "answer_length_stats": stats,
        "learning_performance_distribution": dict(lp_scores),
        "knowledge_elements_distribution": dict(ke_scores),
        "skills_distribution": dict(sk_scores),
        "sample_records": sample_records
    }
    with open(os.path.join(RESULTS_DIR, "alice_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return out

# -------------------------------------------------------------
# 6. CSEE Audit
# -------------------------------------------------------------
def audit_csee():
    print("Auditing CSEE...")
    csee_dir = os.path.join(RAW_DIR, "csee")
    p = os.path.join(csee_dir, "train.csv")
    if not os.path.exists(p) or os.path.getsize(p) < 200:
        p = os.path.join(csee_dir, "validation.csv")
        
    all_rows = []
    lengths = []
    overall_scores = []
    content_scores = []
    language_scores = []
    structure_scores = []
    sample_records = []
    
    with open(p, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.DictReader(f)
        for row in reader:
            all_rows.append(row)
            essay = (row.get("essay") or "").strip()
            prompt = (row.get("prompt") or "").strip()
            if essay:
                lengths.append(count_words(essay))
            for col, target in [("overall_score", overall_scores), ("content_score", content_scores), ("language_score", language_scores), ("structure_score", structure_scores)]:
                val = row.get(col)
                if val:
                    try:
                        target.append(float(val))
                    except (ValueError, TypeError):
                        pass
            if len(sample_records) < 3 and essay:
                sample_records.append({
                    "essay_id": row.get("essay_id"),
                    "prompt": prompt[:200] + "...",
                    "essay_sample": essay[:300] + "...",
                    "overall_score": row.get("overall_score"),
                    "content_score": row.get("content_score"),
                    "language_score": row.get("language_score"),
                    "structure_score": row.get("structure_score")
                })
                
    stats = calc_length_stats(lengths)
    out = {
        "dataset_name": "CSEE (Chinese Student English Essays)",
        "domain": "English (ESL / EFL High School)",
        "educational_level": "High School (Grades 10-12)",
        "total_records_analyzed": len(all_rows),
        "length_stats": stats,
        "score_stats": {
            "overall_mean": round(float(np.mean(overall_scores)), 2) if overall_scores else None,
            "overall_max": float(np.max(overall_scores)) if overall_scores else None,
            "content_mean": round(float(np.mean(content_scores)), 2) if content_scores else None,
            "language_mean": round(float(np.mean(language_scores)), 2) if language_scores else None,
            "structure_mean": round(float(np.mean(structure_scores)), 2) if structure_scores else None,
        },
        "sample_records": sample_records
    }
    with open(os.path.join(RESULTS_DIR, "csee_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return out

# -------------------------------------------------------------
# 7. ASAP++ Audit
# -------------------------------------------------------------
def audit_asap_plus_plus():
    print("Auditing ASAP++...")
    p = os.path.join(RAW_DIR, "asap_plus_plus", "train.csv")
    if not os.path.exists(p) or os.path.getsize(p) < 200:
        p = os.path.join(RAW_DIR, "asap_plus_plus", "validation.csv")
        
    all_rows = []
    lengths = []
    trait_scores = defaultdict(list)
    sample_records = []
    traits = ["Content", "Organization", "Word Choice", "Sentence Fluency", "Conventions", "Prompt Adherence"]
    
    with open(p, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.DictReader(f)
        for row in reader:
            all_rows.append(row)
            essay = (row.get("essay") or "").strip()
            if essay:
                lengths.append(count_words(essay))
            for t in traits:
                val = row.get(t)
                if val:
                    try:
                        trait_scores[t].append(float(val))
                    except (ValueError, TypeError):
                        pass
            if len(sample_records) < 3 and essay:
                sample_records.append({
                    "essay_id": row.get("essay_id"),
                    "essay_set": row.get("essay_set"),
                    "essay_sample": essay[:300] + "...",
                    "traits": {t: row.get(t) for t in traits}
                })
                
    stats = calc_length_stats(lengths)
    trait_summary = {}
    for t in traits:
        vals = trait_scores[t]
        if vals:
            trait_summary[t] = {
                "mean": round(float(np.mean(vals)), 2),
                "min": float(np.min(vals)),
                "max": float(np.max(vals))
            }
            
    out = {
        "dataset_name": "ASAP++",
        "domain": "English Language Arts (Persuasive, Narrative, Expository Essays)",
        "educational_level": "Middle / High School (Grades 7-10)",
        "total_records_analyzed": len(all_rows),
        "length_stats": stats,
        "trait_score_summary": trait_summary,
        "sample_records": sample_records
    }
    with open(os.path.join(RESULTS_DIR, "asap_plus_plus_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return out

# -------------------------------------------------------------
# 8. ASAP-AES Audit
# -------------------------------------------------------------
def audit_asap_aes():
    print("Auditing ASAP-AES...")
    p = os.path.join(RAW_DIR, "asap_aes", "train.csv")
    if not os.path.exists(p) or os.path.getsize(p) < 200:
        p = os.path.join(RAW_DIR, "asap_aes", "validation.csv")
        
    all_rows = []
    lengths = []
    scores = []
    essay_sets = Counter()
    sample_records = []
    
    with open(p, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.DictReader(f)
        for row in reader:
            all_rows.append(row)
            essay = (row.get("essay") or "").strip()
            es_set = row.get("essay_set")
            if es_set:
                essay_sets[es_set] += 1
            if essay:
                lengths.append(count_words(essay))
            score = row.get("domain1_score")
            if score:
                try:
                    scores.append(float(score))
                except (ValueError, TypeError):
                    pass
            if len(sample_records) < 3 and essay:
                sample_records.append({
                    "essay_id": row.get("essay_id"),
                    "essay_set": es_set,
                    "essay_sample": essay[:300] + "...",
                    "domain1_score": score,
                    "rater1_domain1": row.get("rater1_domain1"),
                    "rater2_domain1": row.get("rater2_domain1")
                })
                
    stats = calc_length_stats(lengths)
    out = {
        "dataset_name": "ASAP-AES",
        "domain": "English Essays (Hewlett Foundation)",
        "educational_level": "Middle / High School (Grades 7-10)",
        "total_records_analyzed": len(all_rows),
        "essay_set_counts": dict(essay_sets),
        "length_stats": stats,
        "score_stats": {
            "mean": round(float(np.mean(scores)), 2) if scores else None,
            "min": float(np.min(scores)) if scores else None,
            "max": float(np.max(scores)) if scores else None,
        },
        "sample_records": sample_records
    }
    with open(os.path.join(RESULTS_DIR, "asap_aes_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return out

# -------------------------------------------------------------
# 9. ASAG2024 Audit (Parquet)
# -------------------------------------------------------------
def audit_asag2024():
    print("Auditing ASAG2024...")
    train_p = os.path.join(RAW_DIR, "asag2024", "train.parquet")
    test_p = os.path.join(RAW_DIR, "asag2024", "test.parquet")
    if not os.path.exists(train_p):
        return {"error": "ASAG2024 train.parquet not found"}
        
    t_train = pq.read_table(train_p)
    t_test = pq.read_table(test_p) if os.path.exists(test_p) else None
    
    total_records = len(t_train) + (len(t_test) if t_test else 0)
    train_sources = Counter(t_train.column("data_source").to_pylist())
    test_sources = Counter(t_test.column("data_source").to_pylist()) if t_test else Counter()
    
    answers = t_train.column("provided_answer").to_pylist()
    if t_test:
        answers.extend(t_test.column("provided_answer").to_pylist())
        
    lengths = [count_words(a) for a in answers if a]
    stats = calc_length_stats(lengths)
    
    grades = t_train.column("normalized_grade").to_pylist()
    valid_grades = [g for g in grades if g is not None]
    
    sample_records = []
    pydict = t_train.slice(0, 3).to_pydict()
    for i in range(min(3, len(t_train))):
        sample_records.append({
            "data_source": pydict["data_source"][i],
            "question": str(pydict["question"][i])[:200] + "...",
            "reference_answer": str(pydict["reference_answer"][i])[:200] + "...",
            "provided_answer": str(pydict["provided_answer"][i])[:250] + "...",
            "grade": pydict["grade"][i],
            "normalized_grade": pydict["normalized_grade"][i]
        })
        
    out = {
        "dataset_name": "ASAG2024",
        "domain": "Multi-domain Short Answer Benchmark (SciEntsBank, Beetle, SAF, Mohler, Stita, CU-NLP)",
        "educational_level": "Primary to Undergraduate",
        "total_records": total_records,
        "train_records": len(t_train),
        "test_records": len(t_test) if t_test else 0,
        "constituent_source_overlap_train": dict(train_sources),
        "constituent_source_overlap_test": dict(test_sources),
        "length_stats": stats,
        "normalized_grade_stats": {
            "mean": round(float(np.mean(valid_grades)), 2) if valid_grades else None,
            "median": round(float(np.median(valid_grades)), 2) if valid_grades else None,
            "min": float(np.min(valid_grades)) if valid_grades else None,
            "max": float(np.max(valid_grades)) if valid_grades else None,
        },
        "sample_records": sample_records
    }
    with open(os.path.join(RESULTS_DIR, "asag2024_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return out

# -------------------------------------------------------------
# 10. Mohler ASAG Audit (Parquet)
# -------------------------------------------------------------
def audit_mohler():
    print("Auditing Mohler ASAG...")
    oe_p = os.path.join(RAW_DIR, "mohler", "cleaned-oe-00001.parquet")
    if not os.path.exists(oe_p):
        return {"error": "Mohler cleaned-oe parquet not found"}
        
    t = pq.read_table(oe_p)
    answers = t.column("student_answer").to_pylist()
    questions = set(t.column("question").to_pylist())
    lengths = [count_words(a) for a in answers if a]
    stats = calc_length_stats(lengths)
    
    g1 = t.column("score_grader_1").to_pylist()
    g2 = t.column("score_grader_2").to_pylist()
    avg = t.column("score_avg").to_pylist()
    valid_avg = [a for a in avg if a is not None]
    
    sample_records = []
    pydict = t.slice(0, 3).to_pydict()
    for i in range(min(3, len(t))):
        sample_records.append({
            "id": pydict["id"][i],
            "question": str(pydict["question"][i])[:200] + "...",
            "instructor_answer": str(pydict["instructor_answer"][i])[:200] + "...",
            "student_answer": str(pydict["student_answer"][i])[:250] + "...",
            "score_grader_1": pydict["score_grader_1"][i],
            "score_grader_2": pydict["score_grader_2"][i],
            "score_avg": pydict["score_avg"][i]
        })
        
    diffs = [abs(a - b) for a, b in zip(g1, g2) if a is not None and b is not None]
    
    out = {
        "dataset_name": "Mohler ASAG (Texas CS)",
        "domain": "Computer Science (Data Structures)",
        "educational_level": "Undergraduate",
        "total_open_ended_records": len(t),
        "total_unique_questions": len(questions),
        "length_stats": stats,
        "inter_rater_stats": {
            "mean_diff": round(float(np.mean(diffs)), 2) if diffs else None,
            "exact_agreement_pct": round(float(np.sum(np.array(diffs) == 0) / len(diffs) * 100), 2) if diffs else None,
            "within_1_point_pct": round(float(np.sum(np.array(diffs) <= 1.0) / len(diffs) * 100), 2) if diffs else None,
        },
        "score_avg_stats": {
            "mean": round(float(np.mean(valid_avg)), 2) if valid_avg else None,
            "min": float(np.min(valid_avg)) if valid_avg else None,
            "max": float(np.max(valid_avg)) if valid_avg else None,
        },
        "sample_records": sample_records
    }
    with open(os.path.join(RESULTS_DIR, "mohler_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return out

def main():
    res = {}
    res["rice_chem"] = audit_rice_chem()
    res["jorgpt"] = audit_jorgpt()
    res["dsa_rubriceval"] = audit_dsa_rubriceval()
    res["medly"] = audit_medly()
    res["alice"] = audit_alice()
    res["csee"] = audit_csee()
    res["asap_plus_plus"] = audit_asap_plus_plus()
    res["asap_aes"] = audit_asap_aes()
    res["asag2024"] = audit_asag2024()
    res["mohler"] = audit_mohler()
    
    summary_path = os.path.join(RESULTS_DIR, "all_audits_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    print("\nAll 10 dataset audits completed successfully! Saved to:", summary_path)

if __name__ == "__main__":
    main()
