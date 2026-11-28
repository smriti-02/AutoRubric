import urllib.request
import json

repos = ['nlpatunt/D_Rice_Chem', 'nlpatunt/D_CSEE', 'nlpatunt/D_ASAP_plus_plus', 'nlpatunt/D_ASAP-AES', 'Meyerger/ASAG2024', 'nkazi/MohlerASAG']
for repo in repos:
    url = f'https://huggingface.co/api/datasets/{repo}'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as r:
            data = json.loads(r.read())
            print(f'=== {repo} ===')
            for s in data.get('siblings', []):
                print(f'  {s.get("rfilename")}')
    except Exception as e:
        print(f'{repo} err: {e}')
