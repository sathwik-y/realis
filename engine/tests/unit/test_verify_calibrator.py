from types import SimpleNamespace

from vic.verify.calibrator import compute_status, raw_confidence


def ep(confidence=0.5):
    return SimpleNamespace(confidence=confidence, key="GET /x")


def pr(ran, outcomes=None, safety="SAFE_READ"):
    records = [SimpleNamespace(outcome=o) for o in (outcomes or [])]
    return SimpleNamespace(ran=ran, records=records, safety_class=safety)


def test_docs_only_when_not_run():
    assert compute_status(ep(), pr(False)) == "DOCS_ONLY"


def test_verified_on_match():
    assert compute_status(ep(), pr(True, ["MATCH"])) == "VERIFIED"


def test_broken_on_404():
    assert compute_status(ep(), pr(True, ["ENDPOINT_404"])) == "BROKEN_IN_DOCS"


def test_partial_on_auth():
    assert compute_status(ep(), pr(True, ["AUTH_REQUIRED_BUT_UNDOCUMENTED"])) == "PARTIAL"


def test_blocked_status():
    assert compute_status(ep(), pr(False, safety="BLOCKED")) == "BLOCKED"


def test_verified_match_is_high():
    assert raw_confidence(ep(0.4), "VERIFIED", pr(True, ["MATCH"])) == 0.95


def test_verified_drift_still_high():
    assert raw_confidence(ep(0.4), "VERIFIED", pr(True, ["SCHEMA_DRIFT_TYPE"])) == 0.9


def test_docs_only_keeps_pregrade():
    assert raw_confidence(ep(0.42), "DOCS_ONLY", None) == 0.42


def test_broken_is_low():
    assert raw_confidence(ep(0.9), "BROKEN_IN_DOCS", pr(True, ["ENDPOINT_404"])) == 0.1
