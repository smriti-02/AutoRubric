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
