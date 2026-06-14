from vic.emit.findings_md import emit_findings_md
from vic.verify.models import Finding


def _f(key, severity, outcome, cassette=None):
    return Finding(key, severity, outcome, f"docs {key}", f"reality {key}", "fix", "exp",
                   None, [], [cassette] if cassette else [])


def test_severity_ordered_and_includes_repro():
    findings = [
        _f("GET /a", "INFO", "SCHEMA_DRIFT_EXTRA_FIELD"),
        _f("GET /b", "CRITICAL", "ENDPOINT_404", cassette="cassettes/run/x.json"),
    ]
    md = emit_findings_md(findings, "Acme")["findings.md"]
    assert "Acme" in md
    assert md.index("CRITICAL") < md.index("INFO")  # critical surfaces first
    assert "cassettes/run/x.json" in md


def test_empty_findings():
    md = emit_findings_md([], "Acme")["findings.md"]
    assert "No discrepancies" in md
