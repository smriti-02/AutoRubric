import time
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

import autorubric.core.db as db_mod
from autorubric.core.config import config


@pytest.fixture
def isolated_app_env(tmp_path, monkeypatch):
    """Configure an isolated temporary SQLite DB and uploads folder for real E2E API verification."""
    db_file = tmp_path / "e2e_test.db"
    uploads_dir = tmp_path / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    test_engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file.as_posix()}",
        echo=False,
        connect_args={"check_same_thread": False},
    )
    test_session_local = sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

    monkeypatch.setattr(config, "UPLOADS_DIR", str(uploads_dir))
    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", test_session_local)

    import autorubric.api.main as main_mod
    import autorubric.api.deps as deps_mod
    import autorubric.api.routers.auth as auth_mod
    import autorubric.api.routers.rubrics as rubrics_mod
    import autorubric.api.routers.submissions as submissions_mod
    import autorubric.api.routers.jobs as jobs_mod
    import autorubric.api.routers.analytics as analytics_mod
    import autorubric.api.routers.results as results_mod
    import autorubric.pipeline.nodes as nodes_mod
    import autorubric.workers.tasks as tasks_mod

    for mod in (main_mod, deps_mod, auth_mod, rubrics_mod, submissions_mod, jobs_mod, analytics_mod, results_mod, tasks_mod):
        if hasattr(mod, "AsyncSessionLocal"):
            monkeypatch.setattr(mod, "AsyncSessionLocal", test_session_local)
    monkeypatch.setattr(main_mod, "engine", test_engine)
    monkeypatch.setattr(auth_mod, "redis_client", None)
    rubrics_mod._rubrics.clear()
    rubrics_mod._rubric_metadata.clear()
    yield main_mod.app


def _build_clean_demo_pdf_bytes() -> bytes:
    """Create a clean wrapped single-column biology submission PDF for E2E testing."""
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    lines = [
        "Student Name: Jordan Lee",
        "Course: Biology 101",
        "Question: Describe the mechanism of photosynthesis in green plants.",
        "Answer:",
        "Chlorophyll in chloroplasts absorbs sunlight.",
        "Carbon dioxide and water react to produce glucose and oxygen.",
    ]
    y = 72
    for line in lines:
        page.insert_text((50, y), line, fontsize=11)
        y += 20
    return doc.tobytes()


def test_real_single_professor_demo_flow_with_explicit_mock_evaluator(isolated_app_env, monkeypatch):
    """End-to-end API -> SQLite DB -> Pipeline -> PDF Annotation -> Results check."""
    monkeypatch.setenv("EVALUATOR_BACKEND", "mock")
    monkeypatch.setenv("EVALUATOR_ALLOW_MOCK_FALLBACK", "false")

    pdf_bytes = _build_clean_demo_pdf_bytes()

    with TestClient(isolated_app_env) as client:
        # 1. Login as seeded professor/admin
        login_res = client.post("/auth/login", json={"username": "admin@example.com", "password": "admin"})
        assert login_res.status_code == 200, login_res.text
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Reject cyclic rubric via compile_rubric
        bad_rubric = {
            "title": "Broken Cycle",
            "criteria": [
                {"id": "c1", "description": "A", "weight": 1.0, "depends_on": ["c2"]},
                {"id": "c2", "description": "B", "weight": 1.0, "depends_on": ["c1"]},
            ],
        }
        assert client.post("/rubrics", json=bad_rubric, headers=headers).status_code == 400

        # 3. Create valid rubric with question & reference answer
        rubric_payload = {
            "title": "Demo Photosynthesis",
            "question": "Describe the mechanism of photosynthesis in green plants.",
            "reference_answer": "Plants convert light energy into chemical energy using chlorophyll in chloroplasts, reacting CO2 and H2O to produce glucose and release oxygen.",
            "criteria": [
                {"id": "c1", "description": "Chlorophyll in chloroplasts absorbs sunlight.", "weight": 4.0, "depends_on": []},
                {"id": "c2", "description": "Carbon dioxide and water react to produce glucose and oxygen.", "weight": 6.0, "depends_on": ["c1"]},
            ],
        }
        r_res = client.post("/rubrics", json=rubric_payload, headers=headers)
        assert r_res.status_code == 200, r_res.text
        rubric_id = r_res.json()["id"]

        # 4. Missing rubric must return 404 (no silent fixture fallback)
        missing_sub = client.post(
            "/submissions",
            data={"rubric_id": "nonexistent_rubric"},
            files={"file": ("sub.pdf", pdf_bytes, "application/pdf")},
            headers=headers,
        )
        assert missing_sub.status_code == 404

        # 5. Submit student PDF
        sub_res = client.post(
            "/submissions",
            data={"rubric_id": rubric_id},
            files={"file": ("student.pdf", pdf_bytes, "application/pdf")},
            headers=headers,
        )
        assert sub_res.status_code == 200, sub_res.text
        job_id = sub_res.json()["job_id"]
        doc_id = sub_res.json()["doc_id"]

        # 6. Poll job status until terminal
        job_data = {}
        for _ in range(30):
            jr = client.get(f"/jobs/{job_id}", headers=headers)
            assert jr.status_code == 200
            job_data = jr.json()
            if job_data["status"] in ("DONE", "NEEDS_REVIEW", "FAILED"):
                break
            time.sleep(0.2)

        assert job_data["status"] in ("DONE", "NEEDS_REVIEW"), f"Unexpected job status: {job_data}"

        # 7. Fetch and verify results, evidence, feedback, provenance, and annotated PDF
        res = client.get(f"/results/{doc_id}", headers=headers)
        assert res.status_code == 200, res.text
        payload = res.json()
        assert payload["total"] > 0
        assert payload["max_total"] == 10.0
        assert payload["annotated_pdf_available"] is True
        assert payload["question"] == rubric_payload["question"]
        assert payload["provenance"]["evaluator"]["actual_evaluator"] == "heuristic_mock"
        assert len(payload["per_criterion"]) == 2
        for crit in payload["per_criterion"]:
            assert crit["criterion_description"]
            assert crit["weight"] > 0
            assert crit["feedback"]

        pdf_res = client.get(f"/results/{doc_id}/pdf", headers=headers)
        assert pdf_res.status_code == 200
        assert pdf_res.content.startswith(b"%PDF-")

        verify_res = client.post(f"/results/{doc_id}/verify", headers=headers)
        assert verify_res.status_code == 200
        assert verify_res.json()["match"] is True


def test_real_checkpoint_fails_loudly_in_e2e_when_cpu_backend_selected(isolated_app_env, monkeypatch):
    """When EVALUATOR_BACKEND=cpu and real DeBERTa weights are incompatible/missing, job must FAIL loudly."""
    monkeypatch.setenv("EVALUATOR_BACKEND", "cpu")
    monkeypatch.setenv("EVALUATOR_ALLOW_MOCK_FALLBACK", "false")

    sample_pdf = Path(__file__).parents[1] / "fixtures" / "extraction" / "clean_single_column.pdf"

    with TestClient(isolated_app_env) as client:
        ready = client.get("/health/ready").json()
        assert ready["status"] == "unhealthy"
        assert ready["provenance"]["evaluator"]["weights_present"] is False

        token = client.post("/auth/login", json={"username": "admin@example.com", "password": "admin"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        r_res = client.post(
            "/rubrics",
            json={
                "title": "CPU Fail Check",
                "criteria": [{"id": "c1", "description": "Chloroplasts absorb light", "weight": 2.0, "depends_on": []}],
            },
            headers=headers,
        )
        rubric_id = r_res.json()["id"]

        sub_res = client.post(
            "/submissions",
            data={"rubric_id": rubric_id},
            files={"file": ("student.pdf", sample_pdf.read_bytes(), "application/pdf")},
            headers=headers,
        )
        job_id = sub_res.json()["job_id"]
        job_data = client.get(f"/jobs/{job_id}", headers=headers).json()
        assert job_data["status"] == "FAILED"
        assert "Evaluator weights not found or incompatible" in (job_data.get("error") or "")

        # Verify retry re-runs the job instead of staying QUEUED
        retry_res = client.post(f"/jobs/{job_id}/retry", headers=headers)
        assert retry_res.status_code == 200
        retried_job = client.get(f"/jobs/{job_id}", headers=headers).json()
        assert retried_job["status"] == "FAILED"
        assert "Evaluator weights not found or incompatible" in (retried_job.get("error") or "")


def test_analytics_summary_and_submissions_empty_and_populated(isolated_app_env, monkeypatch):
    """Analytics summary and submission history return accurate DB aggregations when empty and populated."""
    monkeypatch.setenv("EVALUATOR_BACKEND", "mock")
    monkeypatch.setenv("EVALUATOR_ALLOW_MOCK_FALLBACK", "false")
    pdf_bytes = _build_clean_demo_pdf_bytes()

    with TestClient(isolated_app_env) as client:
        assert client.get("/analytics/summary").status_code == 401
        assert client.get("/submissions").status_code == 401

        token = client.post("/auth/login", json={"username": "admin@example.com", "password": "admin"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        empty_summary = client.get("/analytics/summary", headers=headers)
        assert empty_summary.status_code == 200, empty_summary.text
        empty_data = empty_summary.json()
        assert empty_data["total_evaluated"] == 0
        assert empty_data["average_score"] is None
        assert empty_data["needs_review"] == 0
        assert empty_data["recent_evaluations"] == []
        assert empty_data["evaluations_over_time"] == []
        assert empty_data["average_score_trend"] == []
        assert empty_data["grade_distribution"] == {
            "FULL_CREDIT": 0,
            "PARTIAL_CREDIT": 0,
            "MISCONCEPTION": 0,
            "NO_CREDIT": 0,
        }
        assert client.get("/submissions", headers=headers).json() == []

        rubric_res = client.post(
            "/rubrics",
            json={
                "title": "Photosynthesis Analytics Rubric",
                "criteria": [
                    {"id": "c1", "description": "Chlorophyll in chloroplasts absorbs sunlight.", "weight": 4.0, "depends_on": []},
                    {"id": "c2", "description": "Carbon dioxide and water react to produce glucose and oxygen.", "weight": 6.0, "depends_on": ["c1"]},
                ],
            },
            headers=headers,
        )
        assert rubric_res.status_code == 200
        rubric_json = rubric_res.json()
        assert rubric_json.get("created_at")

        sub_res = client.post(
            "/submissions",
            data={"rubric_id": rubric_json["id"]},
            files={"file": ("jordan_bio.pdf", pdf_bytes, "application/pdf")},
            headers=headers,
        )
        assert sub_res.status_code == 200
        job_id = sub_res.json()["job_id"]
        doc_id = sub_res.json()["doc_id"]

        for _ in range(30):
            jr = client.get(f"/jobs/{job_id}", headers=headers).json()
            if jr["status"] in ("DONE", "NEEDS_REVIEW", "FAILED"):
                break
            time.sleep(0.2)

        populated = client.get("/analytics/summary", headers=headers).json()
        assert populated["total_evaluated"] == 1
        assert populated["total_submissions"] == 1
        assert populated["average_score"] == 100.0
        assert populated["total_rubrics"] >= 1
        assert populated["grade_distribution"]["FULL_CREDIT"] >= 2
        assert len(populated["evaluations_over_time"]) == 1
        assert populated["recent_evaluations"][0]["doc_id"] == doc_id
        assert populated["recent_evaluations"][0]["filename"] == "jordan_bio.pdf"
        assert populated["recent_evaluations"][0]["rubric_title"] == "Photosynthesis Analytics Rubric"
        assert populated["recent_rubrics"][0]["title"] == "Photosynthesis Analytics Rubric"

        history = client.get("/submissions", headers=headers).json()
        assert len(history) == 1
        assert history[0]["doc_id"] == doc_id
        assert history[0]["rubric_title"] == "Photosynthesis Analytics Rubric"
        assert history[0]["total_marks"] == 10.0
        assert history[0]["max_marks"] == 10.0
        assert history[0]["percentage"] == 100.0
