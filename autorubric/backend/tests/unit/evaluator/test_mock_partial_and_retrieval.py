"""Regression tests for mock evaluator partial-credit handling and criterion-specific evidence retrieval."""

from autorubric.contracts import BBox, Label, Rubric, Token
from autorubric.nlp.segmenter import segment
from autorubric.pipeline.nodes import node_audit, node_evaluate, node_score
from autorubric.retrieval.matcher import match


def _os_threads_rubric() -> Rubric:
    return Rubric.model_validate(
        {
            "id": "r-os-threads-mock",
            "title": "OS - Threads",
            "max_score": 10.0,
            "credit_map": {
                "FULL_CREDIT": 1.0,
                "PARTIAL_CREDIT": 0.5,
                "NO_CREDIT": 0.0,
                "MISCONCEPTION": 0.0,
            },
            "criteria": [
                {
                    "id": "c1",
                    "description": "Accurately describes a process as an instance of a program in execution that has its own virtual address space and OS-managed resources.",
                    "weight": 2.0,
                    "depends_on": [],
                },
                {
                    "id": "c2",
                    "description": "Correctly defines a thread as the smallest unit of execution within a process, noting that threads share the process's code, data and resources while maintaining separate stacks and CPU registers.",
                    "weight": 2.0,
                    "depends_on": [],
                },
                {
                    "id": "c3",
                    "description": "Explains that processes provide memory isolation (separate address spaces) whereas threads share the same address space within a process.",
                    "weight": 1.5,
                    "depends_on": [],
                },
                {
                    "id": "c4",
                    "description": "Describes how processes have separate OS resources (e.g., file descriptors, sockets) while threads share those resources of their parent process.",
                    "weight": 1.5,
                    "depends_on": [],
                },
                {
                    "id": "c5",
                    "description": "States that switching between processes generally incurs more overhead than switching between threads, due to the need to change address spaces and more extensive state saving.",
                    "weight": 1.0,
                    "depends_on": [],
                },
                {
                    "id": "c6",
                    "description": "Explains the steps of a context switch: the OS saves the current execution state (registers, program counter, possibly stack pointer) and restores the saved state of the next scheduled process or thread.",
                    "weight": 2.0,
                    "depends_on": [],
                },
            ],
        }
    )


def _run_mock_pipeline(answer_text: str, rubric: Rubric, monkeypatch, doc_id: str = "doc-mock"):
    monkeypatch.setenv("EVALUATOR_BACKEND", "mock")
    tokens = [
        Token(
            id=f"tok_{i}",
            text=word,
            page=1,
            bbox=BBox(x=50.0 + (i % 10) * 45.0, y=60.0 + (i // 10) * 18.0, w=35.0, h=11.0, page=1),
            block_id="b1_0",
            is_hidden=False,
        )
        for i, word in enumerate(answer_text.split())
    ]
    props = segment(tokens, doc_id=doc_id)
    candidates = match(props, rubric)
    state = {
        "doc_id": doc_id,
        "rubric": rubric,
        "rubric_metadata": {
            "question": "Explain processes, threads, memory isolation, resource sharing, and context switching.",
            "reference_answer": "",
        },
        "tokens": tokens,
        "propositions": props,
        "candidates": candidates,
        "pdf_bytes": b"",
    }
    state = node_evaluate(state)
    state = node_audit(state)
    state = node_score(state)
    by_cid = {cr["criterion_id"]: cr for cr in state["enriched_score_data"]["per_criterion"]}
    return state["score"], by_cid


def test_partial_os_threads_answer_scores_partial_with_criterion_specific_evidence(monkeypatch):
    rubric = _os_threads_rubric()
    answer = (
        "A process is a program that is running. "
        "A thread is a smaller part of a process. "
        "Multiple threads can run within a process and share resources. "
        "Processes use separate memory. "
        "Context switching happens when the CPU changes from one task to another."
    )
    score_res, by_cid = _run_mock_pipeline(answer, rubric, monkeypatch, doc_id="doc-partial")

    assert score_res.needs_review is False
    # c1..c4 = PARTIAL_CREDIT (0.5 * (2.0 + 2.0 + 1.5 + 1.5) = 3.5), c5..c6 = NO_CREDIT
    assert by_cid["c1"]["label"] == Label.PARTIAL_CREDIT.value
    assert by_cid["c2"]["label"] == Label.PARTIAL_CREDIT.value
    assert by_cid["c3"]["label"] == Label.PARTIAL_CREDIT.value
    assert by_cid["c4"]["label"] == Label.PARTIAL_CREDIT.value
    assert by_cid["c5"]["label"] == Label.NO_CREDIT.value
    assert by_cid["c6"]["label"] == Label.NO_CREDIT.value
    assert score_res.total == 3.5

    # Verify criterion-specific evidence selection
    assert "program that is running" in by_cid["c1"]["evidence_text"].lower()
    assert "smaller part of a process" in by_cid["c2"]["evidence_text"].lower()
    assert "separate memory" in by_cid["c3"]["evidence_text"].lower()
    assert "share resources" in by_cid["c4"]["evidence_text"].lower()
    assert "context switching" in by_cid["c5"]["evidence_text"].lower()
    assert "context switching" in by_cid["c6"]["evidence_text"].lower()
    assert all(cr["trusted"] is True for cr in by_cid.values())


def test_full_os_threads_answer_achieves_full_credit_across_criteria(monkeypatch):
    rubric = _os_threads_rubric()
    full_answer = (
        "A process is a running program instance with its own virtual address space and OS-managed resources. "
        "A thread is the smallest unit of execution within a process sharing process code, data, resources, separate stacks, and CPU registers. "
        "Processes enforce memory isolation using separate address spaces while threads share the same address space within a process. "
        "Processes own separate OS resources like file descriptors and sockets while threads share those parent process resources. "
        "Switching between processes incurs more overhead than switching threads because changing address spaces needs more extensive state saving. "
        "During a context switch the OS saves current execution state registers, program counter, stack pointer then restores the saved state of the next scheduled process or thread."
    )
    score_res, by_cid = _run_mock_pipeline(full_answer, rubric, monkeypatch, doc_id="doc-full")

    assert score_res.needs_review is False
    for cid in ("c1", "c2", "c3", "c4", "c5", "c6"):
        assert by_cid[cid]["label"] == Label.FULL_CREDIT.value
    assert score_res.total == 10.0


def test_incorrect_os_threads_answer_flagged_as_misconception_zero_credit(monkeypatch):
    rubric = _os_threads_rubric()
    incorrect_answer = (
        "A process never has its own virtual address space. "
        "Threads cannot share resources within a process. "
        "Threads maintain their own separate virtual address space rather than sharing memory."
    )
    score_res, by_cid = _run_mock_pipeline(incorrect_answer, rubric, monkeypatch, doc_id="doc-incorrect")

    assert score_res.total == 0.0
    assert by_cid["c1"]["label"] == Label.MISCONCEPTION.value
    assert by_cid["c3"]["label"] == Label.MISCONCEPTION.value
    assert by_cid["c4"]["label"] == Label.MISCONCEPTION.value


def test_irrelevant_answer_receives_no_credit_without_blanket_partial(monkeypatch):
    rubric = _os_threads_rubric()
    irrelevant_answer = "Photosynthesis converts carbon dioxide and water into glucose using chlorophyll in plant chloroplasts."
    score_res, by_cid = _run_mock_pipeline(irrelevant_answer, rubric, monkeypatch, doc_id="doc-irrelevant")

    assert score_res.total == 0.0
    for cid in ("c1", "c2", "c3", "c4", "c5", "c6"):
        assert by_cid[cid]["label"] == Label.NO_CREDIT.value
