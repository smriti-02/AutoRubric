import os
from typing import List, Union, Dict, Any, Tuple
from autorubric.contracts import Classification, Candidate, EvalPair
from .classifier import classify as _real_classify, classify_with_provenance as _real_classify_with_provenance, model_info

__all__ = ["classify", "classify_with_provenance", "model_info"]


def classify(pairs: List[Union[Candidate, EvalPair]]) -> List[Classification]:
    mode = os.environ.get("STAGE_EVALUATION_MODE", "real")
    if mode == "stub":
        from .stub import classify as _stub_classify
        return _stub_classify(pairs)
    return _real_classify(pairs)


def classify_with_provenance(
    pairs: List[Union[Candidate, EvalPair]],
) -> Tuple[List[Classification], Dict[str, Any]]:
    mode = os.environ.get("STAGE_EVALUATION_MODE", "real")
    if mode == "stub":
        from .stub import classify as _stub_classify
        return _stub_classify(pairs), {
            **model_info(),
            "actual_evaluator": "stub_fixture",
            "fallback_used": False,
        }
    return _real_classify_with_provenance(pairs)
