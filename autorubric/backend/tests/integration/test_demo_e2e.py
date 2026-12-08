import json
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
        assert payload["provenance"]["evaluation_status"] == "Evaluation completed by AutoRubric."
        payload_str = json.dumps(payload).lower()
        for forbidden in ("deberta", "groq", "grok", "remote_url", "heuristic_mock", "actual_evaluator", "probabilities"):
            assert forbidden not in payload_str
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


def test_ai_rubric_generation_and_strict_rubric_validation_e2e(isolated_app_env, monkeypatch):
    """Test /rubrics/generate auth, missing inputs/key, mocked provider preview -> approval -> persistence & invalid rubric rejection."""
    from unittest.mock import AsyncMock, patch
    from autorubric.core.config import config

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.setattr(config, "GROQ_API_KEY", "")

    with TestClient(isolated_app_env) as client:
        # Unauthenticated generate must fail 401
        assert client.post("/rubrics/generate", json={}).status_code == 401

        token = client.post("/auth/login", json={"username": "admin@example.com", "password": "admin"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Missing question / ideal answer -> 422
        assert client.post(
            "/rubrics/generate",
            json={
                "title": "OS Quiz",
                "subject": "Operating Systems",
                "question": "",
                "reference_answer": "Processes isolate memory.",
                "total_marks": 10,
            },
            headers=headers,
        ).status_code == 422

        assert client.post(
            "/rubrics/generate",
            json={
                "title": "OS Quiz",
                "subject": "Operating Systems",
                "question": "Explain processes vs threads.",
                "reference_answer": "   ",
                "total_marks": 10,
            },
            headers=headers,
        ).status_code == 422

        # Missing GROQ_API_KEY fails loudly 503 (never fabricates mock rubric)
        no_key_res = client.post(
            "/rubrics/generate",
            json={
                "title": "OS Quiz",
                "subject": "Operating Systems",
                "question": "Define processes and threads and context switching.",
                "reference_answer": "A process isolates memory. A thread shares memory. Context switching saves CPU state.",
                "total_marks": 10,
            },
            headers=headers,
        )
        assert no_key_res.status_code == 503
        assert "GROQ_API_KEY" in no_key_res.json()["detail"]

        # Reject invalid rubrics at POST /rubrics (empty criteria & mismatched max_score)
        assert client.post(
            "/rubrics",
            json={"title": "Empty Rubric", "criteria": [], "max_score": 0},
            headers=headers,
        ).status_code == 400

        assert client.post(
            "/rubrics",
            json={
                "title": "Mismatched Total",
                "criteria": [{"id": "c1", "description": "Explains process", "weight": 4.0, "depends_on": []}],
                "max_score": 10.0,
            },
            headers=headers,
        ).status_code == 400

        # Mocked provider generation -> returns draft preview WITHOUT saving to DB
        class _FakeProvider:
            provider_name = "groq"

            async def generate_raw(self, _req):
                return {
                    "model": "llama-3.3-70b-versatile",
                    "payload": {
                        "criteria": [
                            {
                                "id": "c1",
                                "name": "Process definition",
                                "description": "Defines process as an independent program in execution with isolated memory.",
                                "expected_concepts": ["isolated address space", "PCB"],
                                "weight": 5.0,
                                "depends_on": [],
                            },
                            {
                                "id": "c2",
                                "name": "Thread definition and switching",
                                "description": "Defines thread as shared-memory execution unit and explains context switching.",
                                "expected_concepts": ["shared memory", "context switching"],
                                "weight": 5.0,
                                "depends_on": ["c1"],
                            },
                        ]
                    },
                }

        with patch("autorubric.nlp.rubric_generator.get_rubric_generator_provider", return_value=_FakeProvider()):
            gen_res = client.post(
                "/rubrics/generate",
                json={
                    "title": "OS Processes & Threads",
                    "subject": "Operating Systems",
                    "question": "Define processes and threads and explain context switching.",
                    "reference_answer": "A process isolates memory with a PCB. Threads share memory. Context switching swaps CPU state.",
                    "total_marks": 10,
                },
                headers=headers,
            )
        assert gen_res.status_code == 200, gen_res.text
        draft = gen_res.json()
        assert draft["max_score"] == 10.0
        assert len(draft["criteria"]) == 2
        assert not any(r["title"] == "OS Processes & Threads" for r in client.get("/rubrics").json())

        # Approve & persist generated rubric via POST /rubrics (including full client id/credit_map/max_score payload)
        save_res = client.post(
            "/rubrics",
            json={
                "id": "r-os-approved-1",
                "title": draft["title"],
                "subject": draft["subject"],
                "question": draft["question"],
                "reference_answer": draft["reference_answer"],
                "max_score": draft["max_score"],
                "credit_map": {"FULL_CREDIT": 1.0, "PARTIAL_CREDIT": 0.5, "NO_CREDIT": 0.0, "MISCONCEPTION": 0.0},
                "criteria": draft["criteria"],
            },
            headers=headers,
        )
        assert save_res.status_code == 200, save_res.text
        saved_id = save_res.json()["id"]

        fetched = client.get(f"/rubrics/{saved_id}").json()
        assert fetched["title"] == "OS Processes & Threads"
        assert fetched["subject"] == "Operating Systems"
        assert "context switching" in fetched["question"]
        assert "PCB" in fetched["reference_answer"]
        assert fetched["is_valid"] is True
        assert fetched["criteria"][0]["expected_concepts"] == ["isolated address space", "PCB"]


def test_weighted_average_score_and_legacy_invalid_rubric_handling(isolated_app_env):
    """Analytics weighted average equals sum(awarded)/sum(max)*100 and excludes invalid legacy rubrics."""
    import asyncio
    import autorubric.api.routers.analytics as analytics_mod
    from autorubric.core.db import RubricModel, Submission, Job, Result
    from autorubric.contracts import JobStatus

    with TestClient(isolated_app_env) as client:
        token = client.post("/auth/login", json={"username": "admin@example.com", "password": "admin"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        async def _seed_data():
            async with analytics_mod.AsyncSessionLocal() as session:
                session.add(
                    RubricModel(
                        id="test_r1",
                        title="Test Rubric",
                        data={"id": "test_r1", "title": "Test Rubric", "criteria": [], "max_score": 0},
                    )
                )
                session.add(
                    RubricModel(
                        id="r_w1",
                        title="4-Mark Quiz",
                        data={
                            "id": "r_w1",
                            "title": "4-Mark Quiz",
                            "criteria": [{"id": "c1", "description": "C1", "weight": 4.0, "depends_on": []}],
                            "credit_map": {"FULL_CREDIT": 1.0, "PARTIAL_CREDIT": 0.5, "NO_CREDIT": 0.0, "MISCONCEPTION": 0.0},
                            "max_score": 4.0,
                        },
                    )
                )
                session.add(
                    RubricModel(
                        id="r_w2",
                        title="6-Mark Quiz",
                        data={
                            "id": "r_w2",
                            "title": "6-Mark Quiz",
                            "criteria": [{"id": "c1", "description": "C1", "weight": 6.0, "depends_on": []}],
                            "credit_map": {"FULL_CREDIT": 1.0, "PARTIAL_CREDIT": 0.5, "NO_CREDIT": 0.0, "MISCONCEPTION": 0.0},
                            "max_score": 6.0,
                        },
                    )
                )
                session.add_all([
                    Submission(id="d_a", filename="a.pdf", rubric_id="r_w1"),
                    Submission(id="d_b", filename="b.pdf", rubric_id="r_w2"),
                    Submission(id="d_q", filename="pending.pdf", rubric_id="r_w1"),
                    Job(id="j_a", submission_id="d_a", status=JobStatus.DONE),
                    Job(id="j_b", submission_id="d_b", status=JobStatus.DONE),
                    Job(id="j_q", submission_id="d_q", status=JobStatus.QUEUED),
                    Result(
                        doc_id="d_a",
                        rubric_id="r_w1",
                        total_score=4.0,
                        needs_review=False,
                        data={"total": 4.0, "max_total": 4.0, "rubric_title": "4-Mark Quiz", "per_criterion": [{"label": "FULL_CREDIT"}]},
                    ),
                    Result(
                        doc_id="d_b",
                        rubric_id="r_w2",
                        total_score=2.0,
                        needs_review=True,
                        data={"total": 2.0, "max_total": 6.0, "rubric_title": "6-Mark Quiz", "per_criterion": [{"label": "PARTIAL_CREDIT"}]},
                    ),
                ])
                await session.commit()

        asyncio.run(_seed_data())

        summary = client.get("/analytics/summary", headers=headers).json()
        assert summary["total_evaluated"] == 2
        assert summary["total_submissions"] == 3
        # Weighted average: (4.0 + 2.0) / (4.0 + 6.0) * 100 = 60.0% (not unweighted (100 + 33.3)/2 = 66.7%)
        assert summary["total_awarded_marks"] == 6.0
        assert summary["total_max_marks"] == 10.0
        assert summary["average_score"] == 60.0
        assert summary["invalid_rubrics_count"] == 1
        assert all(r["id"] != "test_r1" for r in summary["recent_rubrics"])

        # GET /rubrics still lists legacy invalid rubric gracefully with is_valid=False
        rubrics_list = client.get("/rubrics").json()
        legacy = next(r for r in rubrics_list if r["id"] == "test_r1")
        assert legacy["is_valid"] is False
