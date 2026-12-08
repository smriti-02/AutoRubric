from unittest.mock import MagicMock, patch

import httpx
import pytest

from autorubric.contracts import EvalPair, Label
from autorubric.evaluator.classifier import classify_with_provenance, model_info


def _sample_pairs():
    return [
        EvalPair(
            prop_id="p1",
            criterion_id="c1",
            proposition_text="Chlorophyll in chloroplasts absorbs sunlight.",
            criterion_text="Explains light absorption by chlorophyll.",
            question_text="Describe photosynthesis.",
            reference_answer="Chlorophyll absorbs sunlight.",
        )
    ]


def test_remote_missing_url_fails_loudly(monkeypatch):
    monkeypatch.setenv("EVALUATOR_BACKEND", "remote")
    monkeypatch.delenv("REMOTE_EVALUATOR_URL", raising=False)
    info = model_info()
    assert info["backend"] == "remote"
    assert info["remote_configured"] is False

    with pytest.raises(RuntimeError, match="REMOTE_EVALUATOR_URL"):
        classify_with_provenance(_sample_pairs())


def test_remote_timeout_and_connect_error_fail_loudly(monkeypatch):
    monkeypatch.setenv("EVALUATOR_BACKEND", "remote")
    monkeypatch.setenv("REMOTE_EVALUATOR_URL", "https://colab.example.com")

    mock_client = MagicMock()
    mock_client.__enter__ = MagicMock(return_value=mock_client)
    mock_client.__exit__ = MagicMock(return_value=False)
    mock_client.post.side_effect = httpx.ReadTimeout("timed out")

    with patch("httpx.Client", return_value=mock_client):
        with pytest.raises(RuntimeError, match="timed out"):
            classify_with_provenance(_sample_pairs())

    mock_client.post.side_effect = httpx.ConnectError("connection refused")
    with patch("httpx.Client", return_value=mock_client):
        with pytest.raises(RuntimeError, match="Failed to connect"):
            classify_with_provenance(_sample_pairs())


def test_remote_non_200_fails_loudly(monkeypatch):
    monkeypatch.setenv("EVALUATOR_BACKEND", "remote")
    monkeypatch.setenv("REMOTE_EVALUATOR_URL", "https://colab.example.com")

    mock_resp = MagicMock()
    mock_resp.status_code = 502
    mock_resp.text = "Bad Gateway"

    mock_client = MagicMock()
    mock_client.__enter__ = MagicMock(return_value=mock_client)
    mock_client.__exit__ = MagicMock(return_value=False)
    mock_client.post.return_value = mock_resp

    with patch("httpx.Client", return_value=mock_client):
        with pytest.raises(RuntimeError, match="HTTP 502"):
            classify_with_provenance(_sample_pairs())


def test_remote_success_maps_label_confidence_and_probabilities(monkeypatch):
    monkeypatch.setenv("EVALUATOR_BACKEND", "remote")
    monkeypatch.setenv("REMOTE_EVALUATOR_URL", "https://colab.example.com/")
    monkeypatch.setenv("REMOTE_EVALUATOR_TOKEN", "secret-tok")

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "predictions": [
            {
                "prop_id": "p1",
                "criterion_id": "c1",
                "label": "FULL_CREDIT",
                "confidence": 0.9412,
                "probabilities": {
                    "FULL_CREDIT": 0.9412,
                    "PARTIAL_CREDIT": 0.041,
                    "MISCONCEPTION": 0.005,
                    "NO_CREDIT": 0.0128,
                },
            }
        ]
    }

    mock_client = MagicMock()
    mock_client.__enter__ = MagicMock(return_value=mock_client)
    mock_client.__exit__ = MagicMock(return_value=False)
    mock_client.post.return_value = mock_resp

    with patch("httpx.Client", return_value=mock_client):
        results, provenance = classify_with_provenance(_sample_pairs())

    assert len(results) == 1
    assert results[0].id == "cls_p1_c1"
    assert results[0].label == Label.FULL_CREDIT
    assert results[0].confidence == 0.9412
    assert provenance["actual_evaluator"] == "remote_deberta"
    assert provenance["fallback_used"] is False
    assert provenance["probabilities"][0]["FULL_CREDIT"] == 0.9412

    call_kwargs = mock_client.post.call_args
    assert call_kwargs.args[0] == "https://colab.example.com/classify"
    assert call_kwargs.kwargs["headers"]["Authorization"] == "Bearer secret-tok"


def test_local_client_to_colab_server_contract_roundtrip(monkeypatch):
    """Verify exact HTTP + schema contract between classifier._classify_remote and colab_inference_server.app."""
    import importlib.util
    import sys
    from pathlib import Path
    from types import SimpleNamespace
    import torch
    from fastapi.testclient import TestClient

    server_path = Path(__file__).resolve().parents[4] / "ml" / "colab_inference_server.py"
    spec = importlib.util.spec_from_file_location("colab_inference_server", server_path)
    colab_mod = importlib.util.module_from_spec(spec)
    sys.modules["colab_inference_server"] = colab_mod
    spec.loader.exec_module(colab_mod)

    class _DummyTokenizer:
        def num_special_tokens_to_add(self, pair=False):
            return 3 if pair else 2

        def encode(self, text, add_special_tokens=False):
            return text.split()

        def __call__(self, text_a, text_b, truncation=None, max_length=512, padding=False):
            assert "Question: Describe photosynthesis." in text_a
            assert "Rubric Criterion: Explains light absorption by chlorophyll." in text_a
            assert "Reference Answer: Chlorophyll absorbs sunlight." in text_a
            assert truncation == "only_first"
            return {
                "input_ids": [1, 2, 3, 4],
                "attention_mask": [1, 1, 1, 1],
            }

        def pad(self, features, padding=True, return_tensors="pt"):
            return {
                "input_ids": torch.tensor([f["input_ids"] for f in features]),
                "attention_mask": torch.tensor([f["attention_mask"] for f in features]),
            }

    class _DummyModel:
        config = SimpleNamespace(architectures=["DebertaV2ForSequenceClassification"])

        def __call__(self, **kwargs):
            # Batch size 1 -> logits favoring index 0 (FULL_CREDIT)
            logits = torch.tensor([[4.0, 0.5, -1.0, -2.0]])
            return SimpleNamespace(logits=logits)

    monkeypatch.setattr(colab_mod, "_DEVICE", "cpu")
    monkeypatch.setattr(
        colab_mod,
        "_load_model",
        lambda: (_DummyModel(), _DummyTokenizer(), dict(colab_mod.DEFAULT_LABEL_MAP)),
    )

    monkeypatch.setenv("EVALUATOR_BACKEND", "remote")
    monkeypatch.setenv("REMOTE_EVALUATOR_URL", "https://colab.example.com")
    monkeypatch.setenv("REMOTE_EVALUATOR_TOKEN", "colab-secret-123")

    colab_client = TestClient(colab_mod.app)

    # /health returns metadata
    health_resp = colab_client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["architecture"] == "DebertaV2ForSequenceClassification"
    assert health_resp.json()["taxonomy"] == ["FULL_CREDIT", "PARTIAL_CREDIT", "MISCONCEPTION", "NO_CREDIT"]

    # Invalid bearer token returns 401
    bad_auth = colab_client.post("/classify", json={"pairs": []}, headers={"Authorization": "Bearer wrong"})
    assert bad_auth.status_code == 401

    # Wire httpx.Client in classifier._classify_remote to forward directly to FastAPI TestClient
    class _ClientBridge:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            path = "/" + url.split("://", 1)[1].split("/", 1)[1]
            return colab_client.post(path, headers=headers, json=json)

    with patch("httpx.Client", _ClientBridge):
        results, provenance = classify_with_provenance(_sample_pairs())

    assert len(results) == 1
    assert results[0].id == "cls_p1_c1"
    assert results[0].label == Label.FULL_CREDIT
    assert results[0].confidence > 0.9
    assert provenance["actual_evaluator"] == "remote_deberta"
    assert provenance["fallback_used"] is False
    assert set(provenance["probabilities"][0].keys()) == {
        "FULL_CREDIT",
        "PARTIAL_CREDIT",
        "MISCONCEPTION",
        "NO_CREDIT",
    }
    assert sum(provenance["probabilities"][0].values()) == pytest.approx(1.0, abs=1e-4)
