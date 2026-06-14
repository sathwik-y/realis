from vic.probe.audit import ProbeAuditor, verify_chain


def _chain(n):
    auditor = ProbeAuditor()
    entries = []
    for i in range(n):
        req = {"method": "GET", "url": f"/x{i}"}
        resp = {"status": 200, "body": {"i": i}}
        prev, entry = auditor.record(req, resp)
        entries.append(
            {"request": req, "response": resp, "prev_entry_hash": prev, "entry_hash": entry}
        )
    return entries


def test_valid_chain_verifies():
    assert verify_chain(_chain(3))


def test_tampered_response_detected():
    entries = _chain(2)
    entries[0]["response"] = {"status": 200, "body": {"i": 999}}  # tamper after the fact
    assert not verify_chain(entries)


def test_broken_linkage_detected():
    entries = _chain(2)
    entries[1]["prev_entry_hash"] = "0" * 64
    assert not verify_chain(entries)
