# Remote DeBERTa Inference on Google Colab

Run the frontend and FastAPI backend locally on your laptop while offloading DeBERTa-v3-base inference to a Google Colab GPU.

## 1. Colab Setup (GPU Runtime)

1. Mount Google Drive and install dependencies in a Colab cell:
   ```python
   from google.colab import drive
   drive.mount('/content/drive')
   !pip install -q fastapi uvicorn transformers torch safetensors
   ```
2. Copy `autorubric/ml/colab_inference_server.py` to Colab (or clone the repo) and start the server:
   ```bash
   CHECKPOINT_DIR="/content/drive/MyDrive/AutoRubric/checkpoint" \
   REMOTE_EVALUATOR_TOKEN="your-secret-token" \
   uvicorn colab_inference_server:app --host 0.0.0.0 --port 8000 &
   ```
3. Expose port `8000` with a tunnel (e.g., `cloudflared tunnel --url http://localhost:8000` or `ngrok http 8000`) and copy the HTTPS URL.

## 2. Local Backend Environment Variables

Set these in PowerShell before starting the local FastAPI backend:

| Variable | Required | Default | Description |
|---|---|---|---|
| `EVALUATOR_BACKEND` | Yes | `cpu` | Set to `remote` to send `EvalPair` batches to Colab. |
| `REMOTE_EVALUATOR_URL` | Yes | `""` | Base HTTPS URL of the Colab tunnel (e.g., `https://xxxx.trycloudflare.com`). |
| `REMOTE_EVALUATOR_TOKEN` | Recommended | `""` | Bearer token matching `REMOTE_EVALUATOR_TOKEN` on Colab. |
| `REMOTE_EVALUATOR_TIMEOUT` | No | `60.0` | HTTP request timeout in seconds. |
| `GROQ_API_KEY` | Optional | `""` | Used only for AI rubric generation (`POST /rubrics/generate`). |

```powershell
cd H:\AutoRubric\autorubric\backend
$env:PYTHONPATH = "H:\AutoRubric\autorubric\backend\src"
$env:EVALUATOR_BACKEND = "remote"
$env:REMOTE_EVALUATOR_URL = "https://your-colab-tunnel-url"
$env:REMOTE_EVALUATOR_TOKEN = "your-secret-token"
C:\Users\Harsh\AppData\Local\Programs\Python\Python313\python.exe -m uvicorn autorubric.api.main:app --host 127.0.0.1 --port 8000
```

If `REMOTE_EVALUATOR_URL` is unreachable, times out, or returns an error, grading fails loudly rather than falling back to mock predictions.
