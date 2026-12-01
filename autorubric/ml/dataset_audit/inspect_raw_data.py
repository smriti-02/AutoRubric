import os

RAW_DIR = os.path.join(os.path.dirname(__file__), "raw_data")

for root, dirs, files in os.walk(RAW_DIR):
    for f in files:
        if f.endswith(('.csv', '.parquet', '.json', '.txt', '.md')):
            p = os.path.join(root, f)
            sz = os.path.getsize(p)
            rel = os.path.relpath(p, RAW_DIR)
            first_line = ""
            try:
                with open(p, 'r', encoding='utf-8', errors='ignore') as fp:
                    first_line = fp.readline().strip()[:100]
            except Exception:
                first_line = "[binary or unreadable]"
            print(f"{rel:50} | {sz:>10} bytes | {first_line}")
