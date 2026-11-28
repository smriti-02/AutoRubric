import os
import requests
import time

RAW_DIR = os.path.join(os.path.dirname(__file__), "raw_data")

hf_files = [
    # RiceChem
    ("rice_chem", "README.md", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/README.md"),
    ("rice_chem", "D_Rice_Chem.py", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/D_Rice_Chem.py"),
    ("rice_chem/Q1", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q1/train.csv"),
    ("rice_chem/Q1", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q1/validation.csv"),
    ("rice_chem/Q1", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q1/test.csv"),
    ("rice_chem/Q2", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q2/train.csv"),
    ("rice_chem/Q2", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q2/validation.csv"),
    ("rice_chem/Q2", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q2/test.csv"),
    ("rice_chem/Q3", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q3/train.csv"),
    ("rice_chem/Q3", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q3/validation.csv"),
    ("rice_chem/Q3", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q3/test.csv"),
    ("rice_chem/Q4", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q4/train.csv"),
    ("rice_chem/Q4", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q4/validation.csv"),
    ("rice_chem/Q4", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/raw/main/Q4/test.csv"),

    # CSEE
    ("csee", "README.md", "https://huggingface.co/datasets/nlpatunt/D_CSEE/raw/main/README.md"),
    ("csee", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_CSEE/raw/main/train.csv"),
    ("csee", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_CSEE/raw/main/validation.csv"),
    ("csee", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_CSEE/raw/main/test.csv"),

    # ASAP++
    ("asap_plus_plus", "README.md", "https://huggingface.co/datasets/nlpatunt/D_ASAP_plus_plus/raw/main/README.md"),
    ("asap_plus_plus", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP_plus_plus/raw/main/train.csv"),
    ("asap_plus_plus", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP_plus_plus/raw/main/validation.csv"),
    ("asap_plus_plus", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP_plus_plus/raw/main/test.csv"),

    # ASAP-AES
    ("asap_aes", "README.md", "https://huggingface.co/datasets/nlpatunt/D_ASAP-AES/raw/main/README.md"),
    ("asap_aes", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP-AES/raw/main/train.csv"),
    ("asap_aes", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP-AES/raw/main/validation.csv"),
    ("asap_aes", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP-AES/raw/main/test.csv"),

    # Mohler
    ("mohler", "README.md", "https://huggingface.co/datasets/nkazi/MohlerASAG/raw/main/README.md"),
    ("mohler", "cleaned-ce-00001.parquet", "https://huggingface.co/datasets/nkazi/MohlerASAG/resolve/main/data/cleaned-ce-00001.parquet"),

    # ASAG2024
    ("asag2024", "README.md", "https://huggingface.co/datasets/Meyerger/ASAG2024/raw/main/README.md"),
    ("asag2024", "test.parquet", "https://huggingface.co/datasets/Meyerger/ASAG2024/resolve/main/test.parquet"),
    ("asag2024", "train.parquet", "https://huggingface.co/datasets/Meyerger/ASAG2024/resolve/main/train.parquet"),
]

def download():
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    for folder, fname, url in hf_files:
        dest_dir = os.path.join(RAW_DIR, folder)
        os.makedirs(dest_dir, exist_ok=True)
        dest_path = os.path.join(dest_dir, fname)
        if os.path.exists(dest_path) and os.path.getsize(dest_path) > 0:
            print(f"[EXISTS] {folder}/{fname} ({os.path.getsize(dest_path)} bytes)")
            continue
        print(f"[DOWNLOADING] {folder}/{fname}...")
        try:
            r = session.get(url, stream=True, timeout=30)
            if r.status_code == 200:
                with open(dest_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=65536):
                        f.write(chunk)
                print(f"[OK] {folder}/{fname} ({os.path.getsize(dest_path)} bytes)")
            else:
                print(f"[ERR] {folder}/{fname}: HTTP {r.status_code}")
        except Exception as e:
            print(f"[FAIL] {folder}/{fname}: {e}")
        time.sleep(0.1)

if __name__ == "__main__":
    download()
