import requests
import os

RAW_DIR = os.path.join(os.path.dirname(__file__), "raw_data")

lfs_files = [
    ("csee", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_CSEE/resolve/main/train.csv?download=true"),
    ("asap_plus_plus", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP_plus_plus/resolve/main/train.csv?download=true"),
    ("asap_aes", "train.csv", "https://huggingface.co/datasets/nlpatunt/D_ASAP-AES/resolve/main/train.csv?download=true"),
]

for folder, fname, url in lfs_files:
    dest_path = os.path.join(RAW_DIR, folder, fname)
    print(f"Downloading LFS file {folder}/{fname}...")
    r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, stream=True)
    if r.status_code == 200:
        with open(dest_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=65536):
                f.write(chunk)
        print(f"  [OK] {folder}/{fname}: {os.path.getsize(dest_path)} bytes")
    else:
        print(f"  [ERR] {folder}/{fname}: HTTP {r.status_code}")
