import os
import urllib.request
import time

RAW_DIR = os.path.join(os.path.dirname(__file__), "raw_data")

downloads = [
    # JorGPT
    ("jorgpt", "dataset_en.csv", "https://zenodo.org/records/18981627/files/dataset_en.csv"),
    
    # RiceChem
    ("rice_chem", "README.md", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/README.md"),
    ("rice_chem", "D_Rice_Chem.py", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/D_Rice_Chem.py"),
    ("rice_chem/Q1", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q1/train.csv"),
    ("rice_chem/Q1", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q1/validation.csv"),
    ("rice_chem/Q1", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q1/test.csv"),
    ("rice_chem/Q2", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q2/train.csv"),
    ("rice_chem/Q2", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q2/validation.csv"),
    ("rice_chem/Q2", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q2/test.csv"),
    ("rice_chem/Q3", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q3/train.csv"),
    ("rice_chem/Q3", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q3/validation.csv"),
    ("rice_chem/Q3", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q3/test.csv"),
    ("rice_chem/Q4", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q4/train.csv"),
    ("rice_chem/Q4", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q4/validation.csv"),
    ("rice_chem/Q4", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_Rice_Chem/resolve/main/Q4/test.csv"),

    # CSEE
    ("csee", "README.md", "https://huggingface.co/datasets/nlpatunt/D_CSEE/resolve/main/README.md"),
    ("csee", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_CSEE/resolve/main/train.csv"),
    ("csee", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_CSEE/resolve/main/validation.csv"),
    ("csee", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_CSEE/resolve/main/test.csv"),

    # ASAP++
    ("asap_plus_plus", "README.md", "https://huggingface.co/datasets/nlpatunt/D_ASAP_plus_plus/resolve/main/README.md"),
    ("asap_plus_plus", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP_plus_plus/resolve/main/train.csv"),
    ("asap_plus_plus", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP_plus_plus/resolve/main/validation.csv"),
    ("asap_plus_plus", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP_plus_plus/resolve/main/test.csv"),

    # ASAP-AES
    ("asap_aes", "README.md", "https://huggingface.co/datasets/nlpatunt/D_ASAP-AES/resolve/main/README.md"),
    ("asap_aes", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP-AES/resolve/main/train.csv"),
    ("asap_aes", "validation.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP-AES/resolve/main/validation.csv"),
    ("asap_aes", "test.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP-AES/resolve/main/test.csv"),

    # Mohler
    ("mohler", "README.md", "https://huggingface.co/datasets/nkazi/MohlerASAG/resolve/main/README.md"),
    ("mohler", "cleaned-ce-00001.parquet", "https://huggingface.co/datasets/nkazi/MohlerASAG/resolve/main/data/cleaned-ce-00001.parquet"),
    ("mohler", "annotations-00001.parquet", "https://huggingface.co/datasets/nkazi/MohlerASAG/resolve/main/data/annotations-00001.parquet"),

    # ASAG2024
    ("asag2024", "README.md", "https://huggingface.co/datasets/Meyerger/ASAG2024/resolve/main/README.md"),
    ("asag2024", "combined_asag2024.parquet", "https://huggingface.co/datasets/Meyerger/ASAG2024/resolve/main/combined_asag2024.parquet"),
]

def download_file(folder, filename, url):
    dest_dir = os.path.join(RAW_DIR, folder)
    os.makedirs(dest_dir, exist_ok=True)
    dest_path = os.path.join(dest_dir, filename)
    if os.path.exists(dest_path) and os.path.getsize(dest_path) > 0:
        print(f"[EXISTS] {folder}/{filename} ({os.path.getsize(dest_path)} bytes)")
        return True
    
    print(f"[DOWNLOADING] {folder}/{filename} from {url}...")
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as response, open(dest_path, 'wb') as out_file:
            data = response.read()
            out_file.write(data)
        print(f"[SUCCESS] {folder}/{filename} ({len(data)} bytes)")
        return True
    except Exception as e:
        print(f"[ERROR] Failed {folder}/{filename}: {e}")
        return False

def main():
    print("Starting downloads to:", RAW_DIR)
    results = {}
    for folder, fname, url in downloads:
        ok = download_file(folder, fname, url)
        results[f"{folder}/{fname}"] = ok
        time.sleep(0.2) # friendly rate limiting
    
    success_count = sum(1 for v in results.values() if v)
    print(f"\nFinished: {success_count}/{len(downloads)} files downloaded successfully.")

if __name__ == "__main__":
    main()
