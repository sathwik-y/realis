def test_put_get_exists_delete(blobstore):
    blobstore.put("docs/a/b.html", b"<html>hi</html>", "text/html")
    assert blobstore.exists("docs/a/b.html")
    assert blobstore.get("docs/a/b.html") == b"<html>hi</html>"
    blobstore.delete("docs/a/b.html")
    assert not blobstore.exists("docs/a/b.html")


def test_presign_returns_url(blobstore):
    blobstore.put("k.txt", b"x")
    url = blobstore.presign_get("k.txt", expires_s=120)
    assert url.startswith("http")
    assert "k.txt" in url


def test_missing_key_not_exists(blobstore):
    assert not blobstore.exists("nope/missing.bin")
