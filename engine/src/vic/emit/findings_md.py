"""Human-readable findings report, severity-ordered."""

from __future__ import annotations

_SEVERITY_ORDER = {"CRITICAL": 0, "MAJOR": 1, "MINOR": 2, "INFO": 3}


def emit_findings_md(findings: list, vendor_name: str = "API") -> dict:
    confirmed = [f for f in findings if getattr(f, "confirmed", True)]
    confirmed.sort(key=lambda f: _SEVERITY_ORDER.get(f.severity, 9))

    lines = [
        f"# {vendor_name} — Verified Findings",
        "",
        f"{len(confirmed)} place(s) where the live API diverges from its documentation, each "
        "verified against a real probe.",
        "",
    ]
    if not confirmed:
        lines.append("_No discrepancies found — docs match reality._")
    for f in confirmed:
        lines.append(f"## [{f.severity}] `{f.endpoint_key}` — {f.outcome}")
        lines.append(f"- **Docs say:** {f.claim_in_docs}")
        lines.append(f"- **Reality:** {f.observed_reality}")
        lines.append(f"- **Suggested fix:** {f.suggested_correction}")
        if f.cassette_s3_keys:
            lines.append(f"- **Reproduce:** replay cassette `{f.cassette_s3_keys[0]}`")
        if f.adversarial_votes:
            v = f.adversarial_votes
            agreed = v["n"] - v["refuted"]
            lines.append(f"- **Adversarial check:** {agreed}/{v['n']} skeptics agreed")
        lines.append("")
    return {"findings.md": "\n".join(lines)}
