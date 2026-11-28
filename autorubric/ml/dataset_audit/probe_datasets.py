import urllib.request
import json
import os

urls = {
    'RiceChem': 'https://huggingface.co/api/datasets/nlpatunt/D_Rice_Chem',
    'CSEE': 'https://huggingface.co/api/datasets/nlpatunt/D_CSEE',
    'ASAG2024': 'https://huggingface.co/api/datasets/Meyerger/ASAG2024',
    'MohlerHF': 'https://huggingface.co/api/datasets/nkazi/MohlerASAG',
    'JorGPT_zenodo_18981627': 'https://zenodo.org/api/records/18981627',
    'JorGPT_zenodo_18369061': 'https://zenodo.org/api/records/18369061',
    'Medly_github': 'https://api.github.com/repos/medlyai/medly-marking-benchmark',
    'DSA_RubricEval_github': 'https://api.github.com/repos/javedkhansheikh-ship-it/DSA-RubricEval',
}

headers = {'User-Agent': 'Mozilla/5.0'}
for name, url in urls.items():
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            print(f'[SUCCESS] {name}: HTTP 200')
            if 'siblings' in data:
                files = [s.get('rfilename') for s in data.get('siblings', [])]
                print(f'   Files ({len(files)}): {files[:8]}')
            elif 'files' in data:
                files = [f.get('key') or f.get('filename') for f in data.get('files', [])]
                print(f'   Files ({len(files)}): {files[:8]}')
            elif 'default_branch' in data:
                print(f"   GitHub Repo default branch: {data.get('default_branch')}, stars: {data.get('stargazers_count')}")
    except Exception as e:
        print(f'[FAIL] {name}: {e}')
