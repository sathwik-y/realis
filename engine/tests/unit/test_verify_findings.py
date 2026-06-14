from types import SimpleNamespace

from vic.verify.findings import generate_findings


def ep():
    return SimpleNamespace(key="GET /users")


def rec(outcome, drifts=None, eh="h1", cassette=None):
    return SimpleNamespace(
        outcome=outcome, drifts=drifts or [], entry_hash=eh, cassette_s3_key=cassette
    )


def pr(*records):
    return SimpleNamespace(records=list(records))


def test_type_drift_finding():
    drift = {"field": "id", "kind": "TYPE", "expected": "integer", "actual": "string"}
    findings = generate_findings(ep(), pr(rec("SCHEMA_DRIFT_TYPE", [drift], cassette="c1")))
    assert len(findings) == 1
    f = findings[0]
    assert f.severity == "MAJOR"
    assert f.outcome == "SCHEMA_DRIFT_TYPE"
    assert "integer" in f.claim_in_docs and "string" in f.observed_reality
    assert "string" in f.suggested_correction
    assert f.cassette_s3_keys == ["c1"]
    assert f.probe_entry_hashes == ["h1"]


def test_404_finding_is_critical():
    findings = generate_findings(ep(), pr(rec("ENDPOINT_404")))
    assert findings[0].severity == "CRITICAL"
    assert findings[0].outcome == "ENDPOINT_404"


def test_dedup_drift_across_records():
    drift = {"field": "id", "kind": "TYPE", "expected": "integer", "actual": "string"}
    findings = generate_findings(
        ep(), pr(rec("SCHEMA_DRIFT_TYPE", [drift]), rec("SCHEMA_DRIFT_TYPE", [drift]))
    )
    assert len(findings) == 1


def test_extra_field_is_info():
    drift = {"field": "x", "kind": "EXTRA", "expected": None, "actual": "boolean"}
    findings = generate_findings(ep(), pr(rec("SCHEMA_DRIFT_EXTRA_FIELD", [drift])))
    assert findings[0].severity == "INFO"
