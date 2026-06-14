from vic.core.hashing import entry_hash


def test_chain_links_differ():
    h1 = entry_hash(None, {"a": 1}, {"b": 2})
    h2 = entry_hash(h1, {"a": 1}, {"b": 2})
    assert h1 != h2
    assert len(h1) == 64


def test_deterministic():
    assert entry_hash("prev", {"x": 1}, {"y": 2}) == entry_hash("prev", {"x": 1}, {"y": 2})


def test_key_order_irrelevant():
    assert entry_hash(None, {"a": 1, "b": 2}, {}) == entry_hash(None, {"b": 2, "a": 1}, {})


def test_changing_request_changes_hash():
    assert entry_hash(None, {"a": 1}, {}) != entry_hash(None, {"a": 2}, {})
