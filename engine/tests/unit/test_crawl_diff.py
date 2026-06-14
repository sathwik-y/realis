from vic.crawler.diff import structural_diff


def test_added_removed_changed_unchanged():
    prev = {"a": "h1", "b": "h2", "c": "h3"}
    curr = {"b": "h2", "c": "h3x", "d": "h4"}
    d = structural_diff(prev, curr)
    assert d.added == ["d"]
    assert d.removed == ["a"]
    assert d.changed == ["c"]
    assert d.unchanged == ["b"]
    assert d.has_changes


def test_no_changes():
    same = {"a": "1", "b": "2"}
    d = structural_diff(same, dict(same))
    assert not d.has_changes
    assert d.unchanged == ["a", "b"]
    assert d.added == [] and d.removed == [] and d.changed == []
