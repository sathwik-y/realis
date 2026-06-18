from vic.inference.confidence import grade, is_substantiated
from vic.inference.models import Conflict, EvidenceItem, InferredEndpoint


def _ep(evidence_types, conflicts=0):
    return InferredEndpoint(
        "GET", "/x", "", [], [], [],
        [EvidenceItem(t, "u", "q", 0.8) for t in evidence_types],
        conflicts=[Conflict("f", [], "n") for _ in range(conflicts)],
    )


def test_code_sample_scores_high():
    assert grade(_ep(["code_sample"])) >= 0.85


def test_prose_scores_lower_than_code_sample():
    assert grade(_ep(["prose"])) < grade(_ep(["code_sample"]))


def test_no_evidence_is_low():
    assert grade(_ep([])) == 0.2


def test_conflicts_reduce_confidence():
    assert grade(_ep(["code_sample"], conflicts=2)) < grade(_ep(["code_sample"]))


def test_bounded_zero_to_one():
    assert 0.0 <= grade(_ep(["prose"], conflicts=10)) <= 1.0


def test_prose_only_is_not_substantiated():
    # Endpoints seen only in prose (no demonstrated call) are hallucination-prone — e.g. an LLM
    # turning a marketing/login page into a "POST /login". They need a concrete demonstration.
    assert is_substantiated(_ep(["code_sample"]))
    assert is_substantiated(_ep(["example_response"]))
    assert is_substantiated(_ep(["openapi_link"]))
    assert is_substantiated(_ep(["prose", "code_sample"]))
    assert not is_substantiated(_ep(["prose"]))
    assert not is_substantiated(_ep([]))
